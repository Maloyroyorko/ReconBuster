"""M18 controlled cloud, role contact, and advisory fixture tests."""
import copy
from dataclasses import FrozenInstanceError, asdict
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from reconbuster import cloud_context_inventory as inventory

P="fixture-project-alpha"
NOW="2026-01-02T00:00:00Z"
RAW=(ROOT/"tests/fixtures/cloud_context/inventory.json").read_bytes()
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


class CloudContextInventory(unittest.TestCase):
    def reject(self,raw,reason,**changes):
        self.assertEqual(run(raw,**changes),inventory.Inventory("rejected",reason))

    def test_fixture_counts_and_kinds(self):
        r=run()
        self.assertEqual((r.status,len(r.records),len(r.evidence),r.duplicates),
                         ("accepted",6,7,1))
        self.assertEqual({kind:sum(x.kind==kind for x in r.records)
                          for kind in ("cloud","contact","advisory")},
                         {"cloud":2,"contact":2,"advisory":2})

    def test_owner_export_cloud_metadata(self):
        r=run(envelope([row()])).records[0]
        self.assertEqual((r.kind,r.label,r.source_kind),("cloud","fixture-storage-alpha","owner_export_fixture"))
        self.assertEqual(dict(r.metadata),{"provider_label":"fixture-cloud","resource_type":"fixture-storage",
                                         "region_label":"fixture-region-one"})

    def test_distinct_cloud_resource_fixture(self):
        r=run(envelope([row(1)])).records[0]
        self.assertEqual(dict(r.metadata)["resource_type"],"fixture-compute")

    def test_role_contact_only(self):
        r=run(envelope([row(2)])).records[0]
        self.assertEqual((r.kind,r.source_kind),("contact","public_role_fixture"))
        self.assertEqual(dict(r.metadata),{"role":"security","address":"security@example.test"})

    def test_second_contact_role(self):
        r=run(envelope([row(3)])).records[0]
        self.assertEqual(dict(r.metadata),{"role":"privacy","address":"privacy@example.test"})

    def test_advisory_context_only(self):
        r=run(envelope([row(4)])).records[0]
        self.assertEqual((r.kind,r.source_kind,r.verification),("advisory","advisory_context_fixture","not_verified"))
        self.assertEqual(dict(r.metadata)["applicability"],"not_assessed")

    def test_distinct_advisory_fixture(self):
        r=run(envelope([row(5)])).records[0]
        self.assertEqual(dict(r.metadata)["advisory_label"],"fixture-advisory-two")

    def test_no_authority_or_verified_finding(self):
        self.assertTrue(all(r.verification=="not_verified" and r.authorization=="not_authorized"
                            for r in run().records))

    def test_no_personal_or_credential_fields(self):
        exported=json.dumps(asdict(run()))
        for value in ("password","credential","private_key","phone","person","access_token"):
            self.assertNotIn('"'+value+'"',exported)

    def test_order_stability(self):
        self.assertEqual(run(envelope(reversed(ROWS))),run())
        self.assertEqual(run(json.dumps(json.loads(RAW),sort_keys=True).encode()),run())

    def test_project_bound_ids(self):
        a=run(envelope([row()])).records[0]
        b=run(envelope([row()],project_key="fixture-project-beta"),project_key="fixture-project-beta").records[0]
        self.assertNotEqual(a.id,b.id)

    def test_distinct_evidence(self):
        r=run(envelope([row(),row(source_ref="fixture-review-two"),row(observed_at=NOW)]))
        self.assertEqual((len(r.records),len(r.evidence),r.duplicates),(1,3,0))
        self.assertEqual({e.observed_at for e in r.evidence},{"2026-01-01T00:00:00Z",NOW})
        self.assertEqual({e.source_kind for e in r.evidence},{"owner_export_fixture"})

    def test_duplicate_evidence(self):
        r=run(envelope([row(),row()]))
        self.assertEqual((len(r.records),len(r.evidence),r.duplicates),(1,1,1))

    def test_unknown_specimen_source_kind_and_kind(self):
        for changes in ({"label":"fixture-other"},{"kind":"other"},{"source_kind":"public_role_fixture"}):
            self.reject(envelope([row(**changes)]),"unapproved_specimen")

    def test_external_resource_rejected(self):
        r=row()
        r["metadata"]["resource_id"]="https://example.com/"
        self.reject(envelope([r]),"unapproved_metadata")
        self.reject(envelope([row(label="https://example.com/")]),"unapproved_specimen")

    def test_unapproved_provider_and_region(self):
        for key in ("provider_label","region_label","resource_type"):
            r=row()
            r["metadata"][key]="fixture-other"
            self.reject(envelope([r]),"unapproved_metadata")

    def test_nonfixture_contact_rejected(self):
        r=row(2)
        r["metadata"]["address"]="person@example.com"
        self.reject(envelope([r]),"unapproved_metadata")
        r=row(2)
        r["metadata"]["person"]="fictional person"
        self.reject(envelope([r]),"unapproved_metadata")

    def test_advisory_applicability_and_real_reference_rejected(self):
        r=row(4)
        r["metadata"]["applicability"]="confirmed"
        self.reject(envelope([r]),"unapproved_metadata")
        r=row(4)
        r["metadata"]["advisory_label"]="unreviewed-reference"
        self.reject(envelope([r]),"unapproved_metadata")

    def test_metadata_types_and_extra_fields(self):
        for field in ("kind","label","source_kind"):
            self.reject(envelope([row(**{field:True})]),"invalid_metadata")
        for val in (None,[],{"provider_label":False}):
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
        invalid=row(2)
        invalid["metadata"]["address"]="arbitrary private value"
        self.reject(envelope([row(),invalid]),"unapproved_metadata")

    def test_no_network_files_execution_or_contact_dispatch(self):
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
