"""M20 fixed synthetic correlation and coverage tests."""
import copy
from dataclasses import FrozenInstanceError
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from reconbuster import correlation_inventory as inventory

P="fixture-project-alpha"
NOW="2026-01-02T00:00:00Z"
RAW=(ROOT/"tests/fixtures/correlation/inventory.json").read_bytes()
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


class CorrelationInventory(unittest.TestCase):
    def reject(self,raw,reason,**changes):
        self.assertEqual(run(raw,**changes),inventory.Inventory("rejected",reason))

    def test_fixture_counts(self):
        r=run()
        self.assertEqual((r.status,len(r.nodes),len(r.edges),len(r.coverage),len(r.evidence),r.duplicates),
                         ("accepted",4,3,6,13,1))

    def test_edge_endpoints_reference_nodes(self):
        r=run()
        ids={n.id for n in r.nodes}
        self.assertTrue(all(e.source_id in ids and e.target_id in ids for e in r.edges))
        self.assertEqual({e.relationship for e in r.edges},{"contains","references","has_review"})

    def test_no_inferred_edges(self):
        r=run(envelope([row(0),row(1),row(2),row(3)]))
        self.assertEqual(len(r.nodes),4)
        self.assertEqual(r.edges,())

    def test_missing_edge_endpoint_rejected(self):
        self.reject(envelope([row(0),row(4)]),"missing_endpoint")

    def test_missing_check_asset_rejected(self):
        self.reject(envelope([row(7)]),"missing_check_asset")

    def test_coverage_complete_and_distinct(self):
        r=run()
        states={c.check_label:c.state for c in r.coverage}
        self.assertEqual(states,{"fixture-inventory-review":"recorded",
              "fixture-content-review":"unavailable","fixture-artifact-review":"not_applicable",
              "fixture-context-review":"conflicting","fixture-posture-review":"not_run",
              "fixture-provenance-review":"not_run"})

    def test_absent_checks_no_evidence(self):
        r=run(envelope())
        self.assertEqual((r.status,r.nodes,r.edges,r.evidence),("accepted",(),(),()))
        self.assertEqual(len(r.coverage),6)
        self.assertTrue(all(c.state=="not_run" and c.evidence_ids==() for c in r.coverage))

    def test_supplied_not_run_is_distinct_evidence(self):
        r=run(envelope([row(0),row(7,state="not_run")]))
        c=next(c for c in r.coverage if c.check_label=="fixture-inventory-review")
        self.assertEqual(c.state,"not_run")
        self.assertEqual(len(c.evidence_ids),1)

    def test_conflict_retains_each_state(self):
        r=run()
        c=next(c for c in r.coverage if c.state=="conflicting")
        e={x.id:x for x in r.evidence}
        self.assertEqual({e[i].state for i in c.evidence_ids},{"recorded","unavailable"})

    def test_evidence_links_are_exact(self):
        r=run()
        e={x.id:x for x in r.evidence}
        for record in (*r.nodes,*r.edges,*r.coverage):
            self.assertTrue(all(e[i].record_id==record.id for i in record.evidence_ids))
        self.assertEqual({i for rec in (*r.nodes,*r.edges,*r.coverage) for i in rec.evidence_ids},set(e))

    def test_distinct_provenance_and_duplicates(self):
        r=run(envelope([row(0),row(0,source_ref="fixture-review-two"),row(0)]))
        self.assertEqual((len(r.nodes),len(r.evidence),r.duplicates),(1,2,1))

    def test_time_distinguishes_evidence(self):
        r=run(envelope([row(0),row(0,observed_at=NOW)]))
        self.assertEqual(len(r.evidence),2)

    def test_duplicate_edges_and_checks(self):
        r=run(envelope([row(0),row(1),row(4),row(4),row(7),row(7)]))
        self.assertEqual((len(r.edges),r.duplicates),(1,2))

    def test_order_stability(self):
        self.assertEqual(run(envelope(reversed(ROWS))),run())
        self.assertEqual(run(json.dumps(json.loads(RAW),sort_keys=True).encode()),run())

    def test_project_bound_identity(self):
        a=run(envelope([row(0)]))
        b=run(envelope([row(0)],project_key="fixture-project-beta"),project_key="fixture-project-beta")
        self.assertNotEqual(a.nodes[0].id,b.nodes[0].id)
        self.assertTrue({x.id for x in a.coverage}.isdisjoint(x.id for x in b.coverage))

    def test_no_authorization(self):
        self.assertTrue(all(n.authorization=="not_authorized" for n in run().nodes))

    def test_external_nodes_and_wrong_type_rejected(self):
        for changes in ({"label":"https://example.com/"},{"node_kind":"other"},{"label":[]},
                        {"label":"fixture-other"}):
            self.reject(envelope([row(0,**changes)]),"unapproved_specimen")

    def test_unapproved_relationship_and_endpoints(self):
        for changes in ({"relationship":"other"},{"target_label":"fixture-review"},
                        {"source_label":"fixture-document"}):
            self.reject(envelope([row(4,**changes)]),"unapproved_specimen")

    def test_unapproved_check_and_states(self):
        self.reject(envelope([row(7,check_label="fixture-other")]),"unapproved_specimen")
        for state in ("verified","conflicting","scheduled",None,[]):
            self.reject(envelope([row(7,state=state)]),"invalid_coverage_state")

    def test_schema_and_kinds(self):
        self.reject(envelope([row(0,extra=True)]),"invalid_fields")
        self.reject(envelope([None]),"invalid_fields")
        self.reject(envelope([row(0,kind="other")]),"invalid_kind")
        self.reject(envelope(extra=True),"invalid_fields")

    def test_context_and_version(self):
        self.reject(RAW,"offline_fixture_required",mode="live")
        self.reject(envelope(mode="live"),"context_mismatch")
        self.reject(envelope(project_key="fixture-project-beta"),"context_mismatch")
        for version in (True,2,"1"):
            self.reject(envelope(version=version),"unsupported_version")

    def test_timestamp_validation(self):
        for value in ("2026-02-30T00:00:00Z","2026-01-01",None):
            self.reject(envelope([row(0,observed_at=value)]),"invalid_timestamp")
        self.reject(envelope([row(0,observed_at="2026-01-03T00:00:00Z")]),"future_timestamp")

    def test_source_and_project_labels(self):
        self.reject(envelope([row(0,source_ref="arbitrary")]),"invalid_fixture_label")
        self.reject(RAW,"invalid_fixture_label",project_key="real")

    def test_duplicate_fields_and_bad_json(self):
        self.reject(b'{"version":1,"version":1}',"duplicate_field")
        for raw in (b"{",b"\xff",b'{"x":NaN}'):
            self.reject(raw,"invalid_json")
        deep=run(b"["*2000+b"]"*2000)
        self.assertEqual(deep.status,"rejected")
        self.assertIn(deep.reason,("invalid_json","invalid_fields"))

    def test_bounds(self):
        self.reject(b" "*(inventory.MAX_BYTES+1),"input_limit")
        self.reject(envelope([row(0)]*(inventory.MAX_RECORDS+1)),"record_limit")

    def test_atomic_rejection_no_input_echo(self):
        self.reject(envelope([row(0),row(0,label="arbitrary private input")]),"unapproved_specimen")

    def test_no_network_files_execution_or_dispatch(self):
        with patch("socket.socket",side_effect=AssertionError), \
             patch("socket.getaddrinfo",side_effect=AssertionError), \
             patch("subprocess.Popen",side_effect=AssertionError), \
             patch("builtins.open",side_effect=AssertionError), \
             patch("builtins.eval",side_effect=AssertionError), \
             patch("builtins.exec",side_effect=AssertionError):
            self.assertEqual(run().status,"accepted")

    def test_immutable_results(self):
        with self.assertRaises(FrozenInstanceError):
            run().coverage[0].state="verified"
