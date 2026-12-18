"""M14 closed-world content fixture tests."""
from dataclasses import FrozenInstanceError
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from reconbuster import content_inventory as content

P = "fixture-project-alpha"
NOW = "2026-01-02T00:00:00Z"
RAW = (ROOT / "tests/fixtures/content/inventory.json").read_bytes()


def page(**changes):
    row = dict(kind="page", fixture_id="fixture-home", path="/", method="GET",
               media="fixture-document", source_ref="fixture-review-one",
               observed_at="2026-01-01T00:00:00Z")
    row.update(changes)
    return row


def link(**changes):
    row = dict(kind="link", fixture_id="fixture-guide", path="/guide", method="GET",
               source_fixture="fixture-home", source_ref="fixture-review-one",
               observed_at="2026-01-01T00:00:00Z")
    row.update(changes)
    return row


def envelope(rows=(), **changes):
    data = dict(version=1, mode=content.MODE, project_key=P, records=list(rows))
    data.update(changes)
    return json.dumps(data).encode()


def run(raw=RAW, **changes):
    opts = dict(project_key=P, mode=content.MODE, as_of=NOW)
    opts.update(changes)
    return content.ingest(raw, **opts)


class ContentInventory(unittest.TestCase):
    def reject(self, raw, reason, **changes):
        self.assertEqual(run(raw, **changes), content.Inventory("rejected", reason))

    def test_fixture_counts_and_distinct_evidence(self):
        r = run()
        self.assertEqual((r.status, len(r.records), len(r.evidence), r.duplicates),
                         ("accepted", 5, 6, 1))
        self.assertEqual(sorted(len(x.evidence_ids) for x in r.records), [1,1,1,1,2])

    def test_link_is_not_visit(self):
        r = run(envelope([page(), link()]))
        self.assertEqual(sum(x.kind == "page" for x in r.records), 1)
        self.assertFalse(any(x.kind == "page" and x.fixture_id == "fixture-guide" for x in r.records))
        self.assertTrue(all(x.authorization == "not_authorized" for x in r.records))

    def test_order_independent(self):
        data = json.loads(RAW)
        data["records"].reverse()
        self.assertEqual(run(json.dumps(data).encode()), run())

    def test_empty_inventory(self):
        self.assertEqual(run(envelope()), content.Inventory("accepted", "fixture_inventory"))

    def test_identity_project_bound(self):
        a = run(envelope([page()]))
        b = run(envelope([page()], project_key="fixture-project-beta"),
                project_key="fixture-project-beta")
        self.assertNotEqual(a.records[0].id, b.records[0].id)

    def test_get_and_head_remain_distinct(self):
        r = run(envelope([page(), page(method="HEAD")]))
        self.assertEqual({x.method for x in r.records}, {"GET","HEAD"})

    def test_source_and_timestamp_provenance(self):
        r = run(envelope([page(), page(source_ref="fixture-review-two"),
                          page(observed_at=NOW)]))
        self.assertEqual(len(r.records), 1)
        self.assertEqual(len(r.evidence), 3)
        self.assertEqual({e.observed_at for e in r.evidence}, {"2026-01-01T00:00:00Z",NOW})

    def test_nonfixture_and_path_aliases_rejected(self):
        for path in ("https://example.com/", "//example.test/", "/%67uide", "/./", "/?q=x", "/#x"):
            self.reject(envelope([page(path=path)]), "unapproved_fixture_pair")
        self.reject(envelope([page(fixture_id="fixture-other")]), "unapproved_fixture_pair")
        self.reject(envelope([page(path="/guide")]), "unapproved_fixture_pair")

    def test_mutating_and_unknown_methods(self):
        for method in ("POST","PUT","DELETE","PATCH","OPTIONS","get","TRACE",None,[]):
            self.reject(envelope([page(method=method)]), "unapproved_fixture_pair")

    def test_link_pair_must_be_approved(self):
        self.reject(envelope([page(), link(method="HEAD")]), "unapproved_fixture_link")
        self.reject(envelope([page(), link(source_fixture="fixture-about")]), "unapproved_fixture_link")

    def test_link_requires_supplied_source_page(self):
        self.reject(envelope([link()]), "missing_source_page")

    def test_head_only_source_is_not_document_evidence(self):
        self.reject(envelope([page(method="HEAD"), link()]), "missing_source_page")

    def test_unsupported_media_or_content(self):
        self.reject(envelope([page(media="text/html")]), "invalid_media")
        self.reject(envelope([page(content="<html>")]), "invalid_fields")

    def test_timestamp_validation(self):
        for stamp in ("2026-02-30T00:00:00Z","2026-01-01",None):
            self.reject(envelope([page(observed_at=stamp)]), "invalid_timestamp")
        self.reject(envelope([page(observed_at="2026-01-03T00:00:00Z")]), "future_timestamp")

    def test_labels(self):
        self.reject(envelope([page(source_ref="arbitrary")]), "invalid_fixture_label")
        self.reject(envelope([page()]), "invalid_fixture_label", project_key="real")

    def test_mode_and_context(self):
        self.reject(RAW, "offline_fixture_required", mode="live")
        self.reject(envelope(mode="live"), "context_mismatch")
        self.reject(envelope(project_key="fixture-project-beta"), "context_mismatch")

    def test_version_and_exact_schema(self):
        self.reject(envelope(version=True), "unsupported_version")
        self.reject(envelope(version=2), "unsupported_version")
        self.reject(envelope(extra=1), "invalid_fields")
        self.reject(envelope([{"kind":"other"}]), "invalid_kind")
        self.reject(envelope([None]), "invalid_fields")

    def test_duplicate_json_fields(self):
        self.reject(b'{"version":1,"version":1}', "duplicate_field")

    def test_bounds_and_invalid_json(self):
        self.reject(b" " * (content.MAX_BYTES+1), "input_limit")
        self.reject(envelope([page()] * (content.MAX_RECORDS+1)), "record_limit")
        self.reject(b"{", "invalid_json")
        self.reject(b"\xff", "invalid_json")
        self.reject(b'{"x":NaN}', "invalid_json")
        deep = run(b"["*2000+b"]"*2000)
        self.assertEqual(deep.status, "rejected")
        self.assertIn(deep.reason, ("invalid_json", "invalid_fields"))

    def test_atomic_rejection_no_input_echo(self):
        self.reject(envelope([page(), page(path="/sensitive-input")]), "unapproved_fixture_pair")

    def test_no_network_or_dispatch(self):
        with patch("socket.socket", side_effect=AssertionError), \
             patch("socket.getaddrinfo", side_effect=AssertionError), \
             patch("subprocess.Popen", side_effect=AssertionError):
            self.assertEqual(run().status, "accepted")

    def test_immutable_result(self):
        with self.assertRaises(FrozenInstanceError):
            run().records[0].method = "POST"
