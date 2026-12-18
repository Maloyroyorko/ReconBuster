"""M16 fixed synthetic contract and HAR inventory tests."""
import copy
from dataclasses import FrozenInstanceError, asdict
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from reconbuster import api_identity_inventory as inventory

P="fixture-project-alpha"
NOW="2026-01-02T00:00:00Z"
RAW=(ROOT/"tests/fixtures/api_identity/inventory.json").read_bytes()
ROWS=json.loads(RAW)["records"]


def row(i=0, **changes):
    r=copy.deepcopy(ROWS[i])
    r.update(changes)
    return r


def envelope(rows=(), **changes):
    data=dict(version=1,mode=inventory.MODE,project_key=P,records=list(rows))
    data.update(changes)
    return json.dumps(data).encode()


def run(raw=RAW, **changes):
    opts=dict(project_key=P,mode=inventory.MODE,as_of=NOW)
    opts.update(changes)
    return inventory.ingest(raw,**opts)


class ApiIdentityInventory(unittest.TestCase):
    def reject(self,raw,reason,**changes):
        self.assertEqual(run(raw,**changes),inventory.Inventory("rejected",reason))

    def test_fixture_counts(self):
        r=run()
        self.assertEqual((r.status,len(r.records),len(r.evidence),r.duplicates),
                         ("accepted",2,3,1))

    def test_contract_declaration(self):
        r=run(envelope([row()])).records[0]
        self.assertEqual((r.kind,r.operation,r.method,r.path),("contract","fixture-list","GET","/fixture-items"))
        self.assertEqual(r.parameters,(inventory.Parameter("fixture-filter","query",False,"not_supplied"),))
        self.assertEqual(r.identity,(inventory.Identity("fixture-session","header","declared_only","not_supplied"),))

    def test_har_observation(self):
        r=run(envelope([row(1)])).records[0]
        self.assertEqual(r.kind,"har")
        self.assertEqual(r.parameters,(inventory.Parameter("fixture-filter","query",None,"redacted"),))
        self.assertEqual(r.identity,(inventory.Identity("fixture-session","header","presence_only","redacted"),))

    def test_redacted_outputs(self):
        r=run()
        serialized=json.dumps(asdict(r))
        for text in ("fixture-private-marker","fixture-value-one","https://","queryString","headersSize"):
            self.assertNotIn(text,serialized)

    def test_no_authorization(self):
        self.assertTrue(all(r.authorization=="not_authorized" for r in run().records))

    def test_distinct_declaration_observation_ids(self):
        a,b=run().records
        self.assertNotEqual(a.id,b.id)
        self.assertEqual(a.operation,b.operation)

    def test_stable_ids_across_order(self):
        self.assertEqual(run(envelope(reversed(ROWS))),run())
        self.assertEqual(run(json.dumps(json.loads(RAW),sort_keys=True).encode()),run())

    def test_project_bound(self):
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

    def test_external_url_rejected(self):
        r=row(1)
        r["document"]["log"]["entries"][0]["request"]["url"]="https://example.com/"
        self.reject(envelope([r]),"specimen_mismatch")

    def test_changed_operation_rejected(self):
        r=row()
        r["document"]["paths"]["/fixture-items"]["post"]=r["document"]["paths"]["/fixture-items"].pop("get")
        self.reject(envelope([r]),"specimen_mismatch")

    def test_changed_parameter_rejected(self):
        r=row()
        r["document"]["paths"]["/fixture-items"]["get"]["parameters"][0]["name"]="other"
        self.reject(envelope([r]),"specimen_mismatch")

    def test_changed_value_rejected_and_not_echoed(self):
        r=row(1)
        r["document"]["log"]["entries"][0]["request"]["headers"][0]["value"]="arbitrary private input"
        self.reject(envelope([row(),r]),"specimen_mismatch")

    def test_type_sensitive_exact_match(self):
        r=row()
        r["document"]["paths"]["/fixture-items"]["get"]["parameters"][0]["required"]=0
        self.reject(envelope([r]),"specimen_mismatch")

    def test_unknown_kind_and_mismatched_document(self):
        self.reject(envelope([row(kind="other")]),"invalid_kind")
        self.reject(envelope([row(kind="har")]),"specimen_mismatch")
        self.reject(envelope([row(document=None)]),"specimen_mismatch")

    def test_unknown_fields(self):
        self.reject(envelope([row(extra=True)]),"invalid_fields")
        self.reject(envelope([None]),"invalid_fields")
        self.reject(envelope(extra=True),"invalid_fields")

    def test_context_and_version(self):
        self.reject(RAW,"offline_fixture_required",mode="live")
        self.reject(envelope(mode="live"),"context_mismatch")
        self.reject(envelope(project_key="fixture-project-beta"),"context_mismatch")
        for version in (True,2,"1"):
            self.reject(envelope(version=version),"unsupported_version")

    def test_timestamp(self):
        for t in ("2026-02-30T00:00:00Z","2026-01-01",None):
            self.reject(envelope([row(observed_at=t)]),"invalid_timestamp")
        self.reject(envelope([row(observed_at="2026-01-03T00:00:00Z")]),"future_timestamp")

    def test_source_labels(self):
        self.reject(envelope([row(source_ref="not-approved")]),"invalid_fixture_label")
        self.reject(RAW,"invalid_fixture_label",project_key="real")

    def test_duplicate_and_bad_json(self):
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
            run().records[0].authorization="authorized"
