"""M17 fixed synthetic exposure metadata and redaction tests."""
import copy
from dataclasses import FrozenInstanceError, asdict
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from reconbuster import exposure_inventory as inventory

P="fixture-project-alpha"
NOW="2026-01-02T00:00:00Z"
RAW=(ROOT/"tests/fixtures/exposure/inventory.json").read_bytes()
ROWS=json.loads(RAW)["records"]


def row(i=0,**changes):
    r=copy.deepcopy(ROWS[i])
    r.update(changes)
    return r


def envelope(rows=(),**changes):
    data=dict(version=1,mode=inventory.MODE,project_key=P,records=list(rows))
    data.update(changes)
    return json.dumps(data).encode()


def run(raw=RAW,**changes):
    opts=dict(project_key=P,mode=inventory.MODE,as_of=NOW)
    opts.update(changes)
    return inventory.ingest(raw,**opts)


class ExposureInventory(unittest.TestCase):
    def reject(self,raw,reason,**changes):
        self.assertEqual(run(raw,**changes),inventory.Inventory("rejected",reason))

    def test_fixture_counts(self):
        r=run()
        self.assertEqual((r.status,len(r.records),len(r.evidence),r.duplicates),
                         ("accepted",3,4,1))

    def test_repository_and_artifact_metadata(self):
        r=run(envelope([row()])).records[0]
        self.assertEqual((r.repository_label,r.revision_label,r.artifact_label,r.media),
                         ("fixture-repository-alpha","fixture-revision-one","fixture-script-alpha","fixture-javascript"))

    def test_pre_labeled_indicator(self):
        r=run(envelope([row()])).records[0]
        self.assertEqual((r.indicator_status,r.value_status),("synthetic_indicator","redacted"))

    def test_no_indicator_not_clearance(self):
        r=run(envelope([row(1)])).records[0]
        self.assertEqual((r.indicator_status,r.value_status,r.verification),
                         ("no_indicator_supplied","not_supplied","not_verified"))

    def test_second_repository_text_specimen(self):
        r=run(envelope([row(2)])).records[0]
        self.assertEqual((r.repository_label,r.artifact_label,r.media),
                         ("fixture-repository-beta","fixture-text-alpha","fixture-text"))

    def test_no_raw_marker_in_exports(self):
        r=run()
        serialized=json.dumps(asdict(r))
        for item in ROWS:
            if item["marker"] is not None:
                self.assertNotIn(item["marker"],serialized)
                self.assertNotIn(item["marker"],repr(r))
        self.assertNotIn('"marker"',serialized)

    def test_marker_never_passed_to_identity_hash(self):
        original=inventory._id
        captured=[]
        def checked(kind,fields):
            captured.append(repr(fields))
            return original(kind,fields)
        with patch.object(inventory,"_id",side_effect=checked):
            self.assertEqual(run().status,"accepted")
        for marker in [item["marker"] for item in ROWS if item["marker"]]:
            self.assertTrue(all(marker not in material for material in captured))

    def test_no_verified_exposure_or_authorization(self):
        self.assertTrue(all(r.verification=="not_verified" and r.authorization=="not_authorized"
                            for r in run().records))

    def test_order_stability(self):
        self.assertEqual(run(envelope(reversed(ROWS))),run())
        self.assertEqual(run(json.dumps(json.loads(RAW),sort_keys=True).encode()),run())

    def test_project_bound_identity(self):
        a=run(envelope([row()])).records[0]
        b=run(envelope([row()],project_key="fixture-project-beta"),project_key="fixture-project-beta").records[0]
        self.assertNotEqual(a.id,b.id)

    def test_distinct_evidence(self):
        r=run(envelope([row(),row(source_ref="fixture-review-two"),row(observed_at=NOW)]))
        self.assertEqual((len(r.records),len(r.evidence),r.duplicates),(1,3,0))
        self.assertEqual({e.observed_at for e in r.evidence},{"2026-01-01T00:00:00Z",NOW})

    def test_duplicate_evidence(self):
        r=run(envelope([row(),row()]))
        self.assertEqual((len(r.records),len(r.evidence),r.duplicates),(1,1,1))

    def test_unapproved_repository_revision_artifact(self):
        for field in ("repository_label","revision_label","artifact_label"):
            self.reject(envelope([row(**{field:"fixture-other"})]),"unapproved_specimen")

    def test_repository_url_and_path_rejected(self):
        self.reject(envelope([row(repository_label="https://example.test/repo")]),"unapproved_specimen")
        self.reject(envelope([row(artifact_label="/tmp/artifact")]),"unapproved_specimen")

    def test_unapproved_marker_and_classification(self):
        for changes in ({"marker":"arbitrary private value"},{"marker":None},
                        {"indicator_status":"verified"},{"media":"fixture-text"}):
            self.reject(envelope([row(**changes)]),"unapproved_specimen")

    def test_negative_fixture_marker_must_be_null(self):
        self.reject(envelope([row(1,marker="SYNTHETIC ONLY - NOT A CREDENTIAL")]),"unapproved_specimen")

    def test_metadata_type_validation(self):
        for field in ("repository_label","revision_label","artifact_label","media","indicator_status","marker"):
            self.reject(envelope([row(**{field:True})]),"invalid_metadata")

    def test_exact_schema(self):
        self.reject(envelope([row(content="arbitrary")]),"invalid_fields")
        self.reject(envelope([None]),"invalid_fields")
        self.reject(envelope(extra=True),"invalid_fields")

    def test_context_and_version(self):
        self.reject(RAW,"offline_fixture_required",mode="live")
        self.reject(envelope(mode="live"),"context_mismatch")
        self.reject(envelope(project_key="fixture-project-beta"),"context_mismatch")
        for version in (True,2,"1"):
            self.reject(envelope(version=version),"unsupported_version")

    def test_timestamp_validation(self):
        for value in ("2026-02-30T00:00:00Z","2026-01-01",None):
            self.reject(envelope([row(observed_at=value)]),"invalid_timestamp")
        self.reject(envelope([row(observed_at="2026-01-03T00:00:00Z")]),"future_timestamp")

    def test_source_and_project_labels(self):
        self.reject(envelope([row(source_ref="arbitrary")]),"invalid_fixture_label")
        self.reject(RAW,"invalid_fixture_label",project_key="real")

    def test_duplicate_fields_bad_json(self):
        self.reject(b'{"version":1,"version":1}',"duplicate_field")
        for raw in (b"{",b"\xff",b'{"x":NaN}'):
            self.reject(raw,"invalid_json")
        deep=run(b"["*2000+b"]"*2000)
        self.assertEqual(deep.status,"rejected")
        self.assertIn(deep.reason,("invalid_json","invalid_fields"))

    def test_limits_and_empty(self):
        self.reject(b" "*(inventory.MAX_BYTES+1),"input_limit")
        self.reject(envelope([row()]*(inventory.MAX_RECORDS+1)),"record_limit")
        self.assertEqual(run(envelope()),inventory.Inventory("accepted","fixture_inventory"))

    def test_atomic_rejection_no_input_echo(self):
        self.reject(envelope([row(),row(marker="private arbitrary value")]),"unapproved_specimen")

    def test_no_network_files_or_execution(self):
        with patch("socket.socket",side_effect=AssertionError), \
             patch("socket.getaddrinfo",side_effect=AssertionError), \
             patch("subprocess.Popen",side_effect=AssertionError), \
             patch("builtins.open",side_effect=AssertionError), \
             patch("builtins.eval",side_effect=AssertionError), \
             patch("builtins.exec",side_effect=AssertionError):
            self.assertEqual(run().status,"accepted")

    def test_immutable(self):
        with self.assertRaises(FrozenInstanceError):
            run().records[0].verification="verified"
