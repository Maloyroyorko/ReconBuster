"""M07 offline mock contract, strict limits, and registry regression tests."""

from dataclasses import FrozenInstanceError
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from reconbuster import adapters as sdk, observation as model, storage

P = "fixture-project-alpha"
Q = "fixture-project-beta"
CAP = "fixture-metadata"
MODE = "offline_fixture"
FIX = ROOT / "tests/fixtures/observations"
CURRENT = (FIX / "current-v2.json").read_text()
LEGACY = (FIX / "legacy-v1.json").read_text()


def record(**changes):
    value = json.loads(LEGACY)
    for key, val in changes.items():
        if key == "kind":
            value["observation"]["kind"] = val
        elif key == "asset":
            value["asset"]["key"] = val
        else:
            value[key] = val
    return model.encode_record(model.migrate_record(json.dumps(value)))


def envelope(records=(), **changes):
    value = {"contract_version": 1, "capability_id": CAP, "mode": MODE,
             "project_key": P, "status": "ok", "reason": None,
             "records": list(records)}
    value.update(changes)
    return json.dumps(value).encode("utf-8")


def validate(raw, cap=CAP, mode=MODE, project=P):
    return sdk.validate_result(cap, mode, project, raw)


class AdapterContracts(unittest.TestCase):
    def rejected(self, raw, status, reason, **context):
        result = validate(raw, **context)
        self.assertEqual((result.status, result.reason, result.records),
                         (status, reason, ()))

    def test_registry_catalog_matches_document(self):
        expected = json.loads((ROOT / "config/fixture-capabilities.json").read_text())
        self.assertEqual(sdk.catalog(), expected)
        self.assertEqual(set(sdk.REGISTRY), {"fixture-coverage", "fixture-inventory", CAP})
        self.assertEqual(expected["eligible_modes"], [MODE])
        self.assertEqual(expected["observation_schema_version"], 2)
        self.assertEqual(expected["limits"], {"output_bytes": 262144, "records": 64})
        expected["capabilities"].clear()
        self.assertEqual(len(sdk.catalog()["capabilities"]), 3)

    def test_registry_and_result_are_immutable(self):
        with self.assertRaises(TypeError):
            sdk.REGISTRY[CAP] = None
        with self.assertRaises(FrozenInstanceError):
            sdk.REGISTRY[CAP].mode = "authorized_active"
        with self.assertRaises(FrozenInstanceError):
            validate(envelope([CURRENT])).status = "failed"

    def test_valid_record_matches_m05(self):
        result = validate(envelope([CURRENT]))
        self.assertEqual((result.status, result.reason), ("valid", "accepted"))
        self.assertEqual(result.records, (model.parse_record(CURRENT),))

    def test_all_registered_capabilities(self):
        for cap, capability in sdk.REGISTRY.items():
            with self.subTest(cap=cap):
                data = record(kind=capability.observation_kind)
                self.assertEqual(validate(envelope([data], capability_id=cap), cap=cap).status, "valid")

    def test_empty_is_not_failure_or_observation(self):
        self.rejected(envelope(), "empty", "no_records")
        self.rejected(b"", "malformed", "missing_envelope")

    def test_mock_failures_have_closed_reason_codes(self):
        for reason in sdk.FAILURE_REASONS:
            self.rejected(envelope(status="failed", reason=reason), "failed", reason)
        for reason in (None, "private diagnostic", [], {"x": "y"}):
            self.rejected(envelope(status="failed", reason=reason), "malformed", "invalid_failure")
        self.rejected(envelope([CURRENT], status="failed", reason="fixture_error"),
                      "malformed", "invalid_failure")

    def test_all_non_fixture_modes_blocked_first(self):
        for mode in (*sdk.DEFERRED_MODES, "active", None, [], True):
            self.rejected(b"", "blocked", "mode_not_eligible", mode=mode)

    def test_unknown_capabilities_and_real_project_strings_blocked(self):
        for cap in ("nmap", "fixture-unknown", [], None):
            self.rejected(b"", "blocked", "unknown_capability", cap=cap)
        for project in ("example.com", "../fixture-alpha", "", 3, "fixture-"):
            self.rejected(b"", "blocked", "invalid_project", project=project)

    def test_invalid_encoding_and_envelope_types(self):
        for raw in (b"\xff", b"{", b"{} garbage", b'{"x":NaN}', b"[[[[]]]]"):
            self.rejected(raw, "malformed", "invalid_envelope")
        for raw in (b"null", b"[]", b"{}", b"2"):
            self.rejected(raw, "malformed", "invalid_fields")
        for raw in ("text", bytearray(b"{}"), None):
            self.rejected(raw, "malformed", "invalid_output_type")

    def test_duplicate_and_unknown_fields(self):
        self.rejected(b'{"status":"ok","status":"failed"}', "malformed", "invalid_envelope")
        self.rejected(envelope(extra="not allowed"), "malformed", "invalid_fields")
        obj = json.loads(envelope())
        del obj["reason"]
        self.rejected(json.dumps(obj).encode(), "malformed", "invalid_fields")

    def test_contract_version_is_exact_integer(self):
        for version in (0, 2, True, 1.0, "1", None):
            self.rejected(envelope(contract_version=version), "malformed", "unsupported_contract")

    def test_envelope_context_is_bound_even_if_empty_or_failed(self):
        for fields in ({"capability_id": "fixture-coverage"}, {"mode": "public_provider"}, {"project_key": Q}):
            for outcome in ({}, {"status": "failed", "reason": "fixture_error"}):
                self.rejected(envelope(**fields, **outcome), "malformed", "context_mismatch")

    def test_invalid_status_and_records(self):
        for status in ("unknown", "empty", True, None, []):
            self.rejected(envelope(status=status), "malformed", "invalid_status")
        self.rejected(envelope(reason="fixture_error"), "malformed", "invalid_status")
        obj = json.loads(envelope())
        obj["records"] = "wrong"
        self.rejected(json.dumps(obj).encode(), "malformed", "invalid_records")

    def test_output_byte_limit_including_exact_boundary(self):
        raw = envelope()
        padded = raw + b" " * (sdk.MAX_OUTPUT_BYTES - len(raw))
        self.rejected(padded, "empty", "no_records")
        self.rejected(padded + b" ", "oversized", "output_limit")

    def test_record_count_limit_including_exact_boundary(self):
        data = [record(asset=f"fixture-asset-{n}") for n in range(sdk.MAX_RECORDS)]
        self.assertEqual(len(validate(envelope(data)).records), sdk.MAX_RECORDS)
        self.rejected(envelope(data + [CURRENT]), "oversized", "record_limit")

    def test_record_size_limit(self):
        self.rejected(envelope([" " * (model.MAX_RECORD_CHARS + 1)]),
                      "oversized", "record_size_limit")

    def test_invalid_record_and_legacy_do_not_partially_succeed(self):
        for invalid in ("not json", LEGACY, 3, '{"schema_version":2,"schema_version":2}'):
            self.rejected(envelope([CURRENT, invalid]), "malformed", "invalid_record")
        changed = json.loads(CURRENT)
        changed["asset"]["id"] = "asset_" + "0" * 64
        self.rejected(envelope([json.dumps(changed)]), "malformed", "invalid_record")

    def test_cross_project_and_kind_mismatch(self):
        for data in (record(project_key=Q), record(kind="coverage")):
            self.rejected(envelope([CURRENT, data]), "malformed", "record_context_mismatch")

    def test_duplicate_observation_rejected_without_partial_results(self):
        self.rejected(envelope([CURRENT, model.encode_record(model.parse_record(CURRENT))]),
                      "malformed", "duplicate_observation")

    def test_order_independent_and_canonical_result(self):
        other = record(asset="fixture-second")
        a = validate(envelope([CURRENT, other]))
        b = validate(envelope([other, model.encode_record(model.parse_record(CURRENT))]))
        self.assertEqual(a, b)
        ids = [r.observation.id for r in a.records]
        self.assertEqual(ids, sorted(ids))

    def test_success_records_fit_existing_storage_contract(self):
        result = validate(envelope([CURRENT]))
        with tempfile.TemporaryDirectory() as folder:
            with storage.ProjectStore(Path(folder), P) as store:
                item = result.records[0]
                task = store.stage("fixture-adapter-task", model.encode_record(item))
                self.assertEqual(store.process_next().id, task)
                self.assertEqual(store.snapshot().observations, (item,))

    def test_mock_validation_no_network_or_subprocess(self):
        with patch.object(socket, "socket", side_effect=AssertionError), \
                patch.object(socket, "getaddrinfo", side_effect=AssertionError), \
                patch.object(subprocess, "Popen", side_effect=AssertionError):
            self.assertEqual(validate(envelope([CURRENT])).status, "valid")
            self.rejected(envelope(status="failed", reason="fixture_timeout"), "failed", "fixture_timeout")


if __name__ == "__main__":
    unittest.main()
