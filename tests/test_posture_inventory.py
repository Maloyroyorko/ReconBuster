"""M19 closed-world posture review metadata tests."""
import copy
from dataclasses import FrozenInstanceError, asdict
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from reconbuster import posture_inventory as inventory

P="fixture-project-alpha"
NOW="2026-01-02T00:00:00Z"
RAW=(ROOT/"tests/fixtures/posture/inventory.json").read_bytes()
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


class PostureInventory(unittest.TestCase):
    def reject(self,raw,reason,**changes):
        self.assertEqual(run(raw,**changes),inventory.Inventory("rejected",reason))

    def test_fixture_counts(self):
        r=run()
        self.assertEqual((r.status,len(r.records),len(r.evidence),r.duplicates),
                         ("accepted",7,8,1))
        self.assertEqual({k:sum(x.kind==k for x in r.records)
                          for k in ("header","tls","dns")},{"header":3,"tls":2,"dns":2})

    def test_header_statuses_remain_distinct(self):
        r=run(envelope([row(0),row(1),row(2)]))
        self.assertEqual({dict(x.metadata)["observation"] for x in r.records},
                         {"control_present","control_missing","unknown"})
        self.assertEqual(len({x.id for x in r.records}),3)

    def test_missing_control_not_verified_vulnerability(self):
        r=run(envelope([row(1)])).records[0]
        self.assertEqual(dict(r.metadata)["observation"],"control_missing")
        self.assertEqual(r.verification,"not_verified")

    def test_present_control_not_clearance(self):
        r=run(envelope([row(0)])).records[0]
        self.assertEqual(r.verification,"not_verified")

    def test_tls_distinct_metadata(self):
        r=run(envelope([row(3),row(4)]))
        self.assertEqual({dict(x.metadata)["observation"] for x in r.records},
                         {"control_present","unknown"})
        self.assertTrue(all(x.source_kind=="tls_review_fixture" for x in r.records))

    def test_dns_review_is_not_takeover_assessment(self):
        r=run(envelope([row(5)])).records[0]
        self.assertEqual(dict(r.metadata)["observation"],"manual_review_requested")
        self.assertEqual((r.takeover_assessment,r.verification),("not_assessed","not_verified"))

    def test_dns_no_label_not_clearance(self):
        r=run(envelope([row(6)])).records[0]
        self.assertEqual(dict(r.metadata)["observation"],"no_review_label_supplied")
        self.assertEqual(r.takeover_assessment,"not_assessed")

    def test_no_authority_or_confirmed_finding(self):
        self.assertTrue(all(r.verification=="not_verified" and
                            r.authorization=="not_authorized" and
                            r.takeover_assessment=="not_assessed" for r in run().records))

    def test_no_resource_reference_or_dispatch_fields(self):
        exported=json.dumps(asdict(run()))
        for field in ("url","hostname","provider","resource_id","command","claim"):
            self.assertNotIn('"'+field+'"',exported)

    def test_order_stability(self):
        self.assertEqual(run(envelope(reversed(ROWS))),run())
        self.assertEqual(run(json.dumps(json.loads(RAW),sort_keys=True).encode()),run())

    def test_project_bound_ids(self):
        a=run(envelope([row()])).records[0]
        b=run(envelope([row()],project_key="fixture-project-beta"),
              project_key="fixture-project-beta").records[0]
        self.assertNotEqual(a.id,b.id)

    def test_distinct_evidence(self):
        r=run(envelope([row(),row(source_ref="fixture-review-two"),row(observed_at=NOW)]))
        self.assertEqual((len(r.records),len(r.evidence),r.duplicates),(1,3,0))
        self.assertEqual({e.source_kind for e in r.evidence},{"header_review_fixture"})
        self.assertEqual({e.observed_at for e in r.evidence},{"2026-01-01T00:00:00Z",NOW})

    def test_duplicate_evidence(self):
        r=run(envelope([row(),row()]))
        self.assertEqual((len(r.records),len(r.evidence),r.duplicates),(1,1,1))

    def test_unapproved_label_source_and_kind(self):
        for changes in ({"label":"fixture-other"},{"kind":"other"},{"source_kind":"dns_review_fixture"}):
            self.reject(envelope([row(**changes)]),"unapproved_specimen")

    def test_arbitrary_control_rejected(self):
        r=row()
        r["metadata"]["control_label"]="fixture-other"
        self.reject(envelope([r]),"unapproved_metadata")

    def test_arbitrary_targets_and_provider_data_rejected(self):
        self.reject(envelope([row(label="https://example.com/")]),"unapproved_specimen")
        for key in ("hostname","provider","resource_id"):
            r=row(5)
            r["metadata"][key]="arbitrary"
            self.reject(envelope([r]),"unapproved_metadata")

    def test_unapproved_verification_and_takeover_labels(self):
        for status in ("verified","confirmed","claimable"):
            r=row(5)
            r["metadata"]["observation"]=status
            self.reject(envelope([r]),"unapproved_metadata")
        self.reject(envelope([row(5,takeover_assessment="confirmed")]),"invalid_fields")

    def test_fixture_specific_observation(self):
        r=row(1)
        r["metadata"]["observation"]="control_present"
        self.reject(envelope([r]),"unapproved_metadata")

    def test_metadata_types_and_extra_fields(self):
        for field in ("kind","label","source_kind"):
            self.reject(envelope([row(**{field:True})]),"invalid_metadata")
        for val in (None,[],{"observation":False}):
            self.reject(envelope([row(metadata=val)]),"unapproved_metadata")
        self.reject(envelope([row(extra=True)]),"invalid_fields")
        self.reject(envelope([None]),"invalid_fields")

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

    def test_duplicate_fields_and_bad_json(self):
        self.reject(b'{"version":1,"version":1}',"duplicate_field")
        for raw in (b"{",b"\xff",b'{"x":NaN}'):
            self.reject(raw,"invalid_json")
        deep=run(b"["*2000+b"]"*2000)
        self.assertEqual(deep.status,"rejected")
        self.assertIn(deep.reason,("invalid_json","invalid_fields"))

    def test_bounds_and_empty(self):
        self.reject(b" "*(inventory.MAX_BYTES+1),"input_limit")
        self.reject(envelope([row()]*(inventory.MAX_RECORDS+1)),"record_limit")
        self.assertEqual(run(envelope()),inventory.Inventory("accepted","fixture_inventory"))

    def test_atomic_rejection_no_input_echo(self):
        invalid=row(5)
        invalid["metadata"]["observation"]="arbitrary private input"
        self.reject(envelope([row(),invalid]),"unapproved_metadata")

    def test_no_network_files_execution_or_mutation(self):
        with patch("socket.socket",side_effect=AssertionError), \
             patch("socket.getaddrinfo",side_effect=AssertionError), \
             patch("subprocess.Popen",side_effect=AssertionError), \
             patch("builtins.open",side_effect=AssertionError), \
             patch("builtins.eval",side_effect=AssertionError), \
             patch("builtins.exec",side_effect=AssertionError):
            self.assertEqual(run().status,"accepted")

    def test_immutable_results(self):
        with self.assertRaises(FrozenInstanceError):
            run().records[0].verification="verified"
