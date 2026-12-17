"""Pure synthetic M05 schema, migration and integrity tests."""

from dataclasses import FrozenInstanceError, replace
import hashlib
import importlib.util
import json
from pathlib import Path
import socket
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "reconbuster_observation_test", ROOT / "src/reconbuster/observation.py")
MODEL = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODEL
SPEC.loader.exec_module(MODEL)
FIX = ROOT / "tests/fixtures/observations"
LEGACY = (FIX / "legacy-v1.json").read_text(encoding="utf-8")
CURRENT = (FIX / "current-v2.json").read_text(encoding="utf-8")
EVIDENCE = (FIX / "fixture-evidence-one.txt").read_bytes()


def changed(text, path, value, remove=False):
    data = json.loads(text)
    obj = data
    for key in path[:-1]:
        obj = obj[key]
    if remove:
        del obj[path[-1]]
    else:
        obj[path[-1]] = value
    return json.dumps(data)


def legacy_change(path, value):
    return MODEL.migrate_record(changed(LEGACY, path, value))


class ObservationModel(unittest.TestCase):
    def assertCode(self, code, callback, *args):
        with self.assertRaises(MODEL.ObservationError) as caught:
            callback(*args)
        self.assertEqual(caught.exception.code, code)
        self.assertEqual(str(caught.exception), code)

    def test_machine_readable_schemas_match_runtime(self):
        for version in (1, 2):
            with self.subTest(version=version):
                document = json.loads((ROOT / f"schemas/observation-v{version}.json").read_text())
                self.assertEqual(document, MODEL.schema_document(version))
                self.assertEqual(document["$schema"], "https://json-schema.org/draft/2020-12/schema")
                self.assertFalse(document["additionalProperties"])
                self.assertEqual(document["properties"]["schema_version"]["const"], version)
        self.assertCode("unsupported_version", MODEL.schema_document, True)
        self.assertCode("unsupported_version", MODEL.schema_document, 3)

    def test_golden_migration_and_round_trip(self):
        current = MODEL.parse_record(CURRENT)
        migrated = MODEL.migrate_record(LEGACY)
        self.assertEqual(current, migrated)
        self.assertEqual(current, MODEL.parse_record(MODEL.encode_record(current)))
        self.assertEqual(current, MODEL.migrate_record(MODEL.encode_record(current)))
        self.assertNotEqual(CURRENT.strip(), MODEL.encode_record(current))
        self.assertEqual(json.loads(MODEL.encode_record(current)), json.loads(CURRENT))

    def test_migration_preserves_all_semantic_values(self):
        old = json.loads(LEGACY)
        new = json.loads(MODEL.encode_record(MODEL.migrate_record(LEGACY)))
        new["schema_version"] = 1
        for obj in (new["asset"], new["observation"], new["provenance"]["evidence"]):
            del obj["id"]
        self.assertEqual(old, new)

    def test_parse_does_not_silently_migrate(self):
        self.assertCode("migration_required", MODEL.parse_record, LEGACY)

    def test_unsupported_versions(self):
        for value in (True, False, "2", None, 0, -1, 3, 2.0):
            with self.subTest(value=value):
                text = changed(CURRENT, ["schema_version"], value)
                self.assertCode("unsupported_version", MODEL.parse_record, text)
                self.assertCode("unsupported_version", MODEL.migrate_record, text)

    def test_deterministic_identity_and_encoding(self):
        first = MODEL.migrate_record(LEGACY)
        reordered = json.dumps(json.loads(LEGACY), sort_keys=True, indent=3)
        self.assertEqual(first, MODEL.migrate_record(reordered))
        self.assertEqual(MODEL.encode_record(first), MODEL.encode_record(MODEL.migrate_record(reordered)))
        self.assertRegex(first.asset.id, r"^asset_[0-9a-f]{64}$")
        self.assertRegex(first.provenance.evidence.id, r"^evidence_[0-9a-f]{64}$")
        self.assertRegex(first.observation.id, r"^observation_[0-9a-f]{64}$")
        # Independent, documented asset identity material.
        material = {"identity_version": 1, "kind": "asset",
                    "fields": {"project": "fixture-project-alpha",
                               "kind": "endpoint", "key": "fixture-asset-one"}}
        raw = json.dumps(material, sort_keys=True, separators=(",", ":")).encode("ascii")
        self.assertEqual(first.asset.id, "asset_" + hashlib.sha256(raw).hexdigest())

    def test_project_isolation(self):
        first = MODEL.migrate_record(LEGACY)
        other = legacy_change(["project_key"], "fixture-project-beta")
        self.assertNotEqual(first.asset.id, other.asset.id)
        self.assertNotEqual(first.provenance.evidence.id, other.provenance.evidence.id)
        self.assertNotEqual(first.observation.id, other.observation.id)
        self.assertCode("identity_mismatch", MODEL.parse_record,
                        changed(CURRENT, ["project_key"], "fixture-project-beta"))

    def test_asset_identity_independent_of_evidence(self):
        first = MODEL.migrate_record(LEGACY)
        second = legacy_change(["provenance", "evidence", "ref"], "fixture-evidence-two")
        self.assertEqual(first.asset.id, second.asset.id)
        self.assertNotEqual(first.provenance.evidence.id, second.provenance.evidence.id)
        self.assertNotEqual(first.observation.id, second.observation.id)

    def test_observation_identity_changes_with_state_and_confidence(self):
        first = MODEL.migrate_record(LEGACY)
        for path, value in (
            (["observation", "state"], "not_observed"),
            (["observation", "confidence"], "low"),
            (["observation", "temporal_status"], "current"),
            (["observation", "observed_at"], "2026-01-02T03:04:06Z"),
            (["provenance", "source_ref"], "fixture-source-two"),
            (["provenance", "collected_at"], "2026-01-02T04:05:07Z"),
            (["provenance", "evidence", "sha256"], "0" * 64),
        ):
            with self.subTest(path=path):
                other = legacy_change(path, value)
                self.assertNotEqual(first.observation.id, other.observation.id)

    def test_reclassification_keeps_identity_without_downgrade(self):
        first = MODEL.migrate_record(LEGACY)
        data = json.loads(LEGACY)
        data["sensitivity"] = "restricted"
        data["provenance"]["evidence"]["sensitivity"] = "restricted"
        other = MODEL.migrate_record(json.dumps(data))
        self.assertNotEqual(first, other)
        self.assertEqual(first.asset.id, other.asset.id)
        self.assertEqual(first.provenance.evidence.id, other.provenance.evidence.id)
        self.assertEqual(first.observation.id, other.observation.id)
        self.assertCode("sensitivity_downgrade", MODEL.migrate_record,
                        changed(LEGACY, ["sensitivity"], "public"))
        self.assertCode("sensitivity_downgrade", MODEL.migrate_record,
                        changed(LEGACY, ["provenance", "evidence", "sensitivity"], "restricted"))

    def test_required_classification_and_provenance(self):
        for path in (["sensitivity"], ["asset", "sensitivity"],
                     ["observation", "sensitivity"], ["provenance"],
                     ["provenance", "source_ref"], ["provenance", "collected_at"],
                     ["provenance", "evidence"], ["provenance", "evidence", "sha256"],
                     ["provenance", "evidence", "sensitivity"]):
            with self.subTest(path=path):
                for text in (LEGACY, CURRENT):
                    self.assertCode("invalid_fields", MODEL.migrate_record,
                                    changed(text, path, None, remove=True))

    def test_tampered_and_missing_ids(self):
        for path, prefix in ((["asset", "id"], "asset_"),
                             (["observation", "id"], "observation_"),
                             (["provenance", "evidence", "id"], "evidence_")):
            with self.subTest(path=path):
                self.assertCode("identity_mismatch", MODEL.parse_record,
                                changed(CURRENT, path, prefix + "0" * 64))
                self.assertCode("invalid_format", MODEL.parse_record,
                                changed(CURRENT, path, "invalid"))
                self.assertCode("invalid_fields", MODEL.parse_record,
                                changed(CURRENT, path, None, remove=True))
                self.assertCode("invalid_fields", MODEL.migrate_record,
                                changed(LEGACY, path, prefix + "0" * 64))

    def test_evidence_integrity(self):
        record = MODEL.parse_record(CURRENT)
        self.assertTrue(MODEL.verify_fixture_evidence(record, EVIDENCE))
        self.assertFalse(MODEL.verify_fixture_evidence(record, EVIDENCE + b"changed"))
        for value in ("text", None, bytearray(EVIDENCE), b"x" * (MODEL.MAX_EVIDENCE_BYTES + 1)):
            with self.subTest(kind=type(value).__name__):
                self.assertCode("invalid_evidence_bytes", MODEL.verify_fixture_evidence, record, value)

    def test_invalid_timestamps_and_order(self):
        for value, code in (
            ("2026-02-30T00:00:00Z", "invalid_timestamp"),
            ("2026-01-02T03:04:60Z", "invalid_timestamp"),
            ("2026-01-02T03:04:05+00:00", "invalid_format"),
            ("2026-01-02", "invalid_format"),
            ("2026-01-02T04:05:07Z", "timestamp_order"),
        ):
            with self.subTest(value=value):
                self.assertCode(code, MODEL.migrate_record,
                                changed(LEGACY, ["observation", "observed_at"], value))

    def test_coverage_state_semantics(self):
        for state in ("not_assessed", "unavailable"):
            data = json.loads(LEGACY)
            data["observation"].update(state=state, confidence="unknown", temporal_status="unknown")
            record = MODEL.migrate_record(json.dumps(data))
            self.assertEqual(record.observation.state, state)
            data["observation"]["confidence"] = "high"
            self.assertCode("inconsistent_state", MODEL.migrate_record, json.dumps(data))
            data["observation"].update(confidence="unknown", temporal_status="current")
            self.assertCode("inconsistent_state", MODEL.migrate_record, json.dumps(data))
        data = json.loads(LEGACY)
        data["observation"].update(state="ambiguous", confidence="high")
        self.assertCode("inconsistent_state", MODEL.migrate_record, json.dumps(data))

    def test_reference_format_and_modes(self):
        for path, value, code in (
            (["project_key"], "../fixture-project", "invalid_format"),
            (["asset", "key"], "https://app.example.test", "invalid_format"),
            (["provenance", "source_ref"], "fixture-source/one", "invalid_format"),
            (["provenance", "evidence", "ref"], "fixture-évidence", "invalid_format"),
            (["provenance", "evidence", "sha256"], "A" * 64, "invalid_format"),
            (["provenance", "evidence", "sha256"], "a" * 63, "invalid_format"),
            (["asset", "kind"], "credential", "invalid_enum"),
            (["observation", "kind"], "vulnerability", "invalid_enum"),
            (["mode"], "live", "invalid_enum"),
            (["provenance", "source_kind"], "network", "invalid_enum"),
            (["sensitivity"], "secret", "invalid_enum"),
            (["asset", "key"], 7, "invalid_type"),
            (["observation", "state"], "confirmed_vulnerability", "invalid_enum"),
        ):
            with self.subTest(path=path, value=value):
                self.assertCode(code, MODEL.migrate_record, changed(LEGACY, path, value))

    def test_unknown_raw_fields_rejected_without_echo(self):
        for path in (["raw"], ["asset", "url"], ["observation", "value"],
                     ["provenance", "payload"], ["provenance", "evidence", "contents"]):
            with self.subTest(path=path):
                self.assertCode("invalid_fields", MODEL.migrate_record,
                                changed(LEGACY, path, "synthetic-private-placeholder"))
        self.assertNotIn("Synthetic ReconBuster observation fixture.", MODEL.encode_record(MODEL.parse_record(CURRENT)))

    def test_duplicate_json_fields(self):
        for text in (LEGACY.replace('"schema_version": 1,', '"schema_version": 1, "schema_version": 1,', 1),
                     LEGACY.replace('"kind": "endpoint",', '"kind": "endpoint", "kind": "endpoint",', 1)):
            self.assertCode("duplicate_field", MODEL.migrate_record, text)

    def test_malformed_inputs_fail_closed(self):
        for text, code in (("", "invalid_json"), ("{", "invalid_json"),
                           ("null", "invalid_fields"), ("[]", "invalid_fields"),
                           ("{}", "unsupported_version"), (None, "invalid_type"),
                           (b"{}", "invalid_type"),
                           ("[" * 2000 + "]" * 2000, "record_too_deep"),
                           (" " * (MODEL.MAX_RECORD_CHARS + 1), "record_too_large")):
            with self.subTest(code=code):
                self.assertCode(code, MODEL.migrate_record, text)

    def test_nesting_ignores_quoted_delimiters(self):
        # A forbidden unknown field is rejected by validation, not depth counting.
        raw = json.loads(LEGACY)
        raw["unexpected"] = ('{[\\"]}' * 20)
        self.assertCode("invalid_fields", MODEL.migrate_record, json.dumps(raw))
        self.assertCode("record_too_deep", MODEL.migrate_record,
                        "[" * (MODEL.MAX_JSON_DEPTH + 1) + "]" * (MODEL.MAX_JSON_DEPTH + 1))

    def test_frozen_model_and_encoder_revalidation(self):
        record = MODEL.parse_record(CURRENT)
        with self.assertRaises(FrozenInstanceError):
            record.asset.key = "fixture-other"
        invalid = replace(record, asset=replace(record.asset, key="fixture-other"))
        self.assertCode("identity_mismatch", MODEL.encode_record, invalid)
        self.assertCode("invalid_type", MODEL.encode_record, replace(record, asset={}))
        self.assertCode("invalid_type", MODEL.encode_record, replace(record, project_key=[]))
        self.assertCode("sensitivity_downgrade", MODEL.encode_record, replace(record, sensitivity="public"))
        self.assertCode("invalid_type", MODEL.encode_record, {})

    def test_no_egress_or_subprocess(self):
        with patch.object(socket, "socket", side_effect=AssertionError("network forbidden")), \
             patch.object(socket, "getaddrinfo", side_effect=AssertionError("DNS forbidden")), \
             patch.object(subprocess, "run", side_effect=AssertionError("subprocess forbidden")):
            record = MODEL.migrate_record(LEGACY)
            self.assertEqual(record, MODEL.parse_record(MODEL.encode_record(record)))
            self.assertTrue(MODEL.verify_fixture_evidence(record, EVIDENCE))
