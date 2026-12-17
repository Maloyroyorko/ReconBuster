"""M10 synthetic DNS metadata and candidate asset tests; no DNS queries."""

from dataclasses import FrozenInstanceError
import json
from pathlib import Path
import socket
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from reconbuster import dns_inventory as dns, scope

FIX = (ROOT / "tests/fixtures/dns/inventory.json").read_bytes()
POLICY = (ROOT / "tests/fixtures/scope/policy.json").read_text()
P = "fixture-project-alpha"
Q = "fixture-project-beta"
NOW = "2026-01-02T03:05:00Z"


def row(**fields):
    d = dict(owner="app.example.test", rrtype="A", value="192.0.2.10",
             priority=None, ttl=3600, observed_at="2026-01-02T03:00:00Z")
    d.update(fields)
    return d


def envelope(records=(), **fields):
    d = dict(version=1, mode=dns.MODE, project_key=P,
             source_ref="fixture-dns-example", records=list(records))
    d.update(fields)
    return json.dumps(d).encode()


def ingest(raw=FIX, **fields):
    kw = dict(project_key=P, mode=dns.MODE, as_of=NOW)
    kw.update(fields)
    return dns.ingest(raw, **kw)


class DNSInventory(unittest.TestCase):
    def rejection(self, raw, reason, status="malformed", **fields):
        self.assertEqual(ingest(raw, **fields), dns.Inventory(status, reason))

    def test_golden_inventory(self):
        result = ingest()
        self.assertEqual((result.status, len(result.records), len(result.candidates), result.duplicates),
                         ("valid", 7, 7, 0))
        self.assertEqual({r.rrtype for r in result.records}, set(dns.TYPES))
        self.assertEqual({c.value for c in result.candidates},
                         {"example.test", "app.example.test", "alias.example.test",
                          "mail.example.test", "ns.example.test", "192.0.2.10", "2001:db8::10"})
        self.assertEqual(sum(r.classification == "explicit_wildcard" for r in result.records), 1)

    def test_canonical_names_and_ipv6(self):
        result = ingest(envelope([row(owner="APP.EXAMPLE.TEST."),
                                  row(rrtype="AAAA", value="2001:0DB8:0000:0000:0000:0000:0000:0010")]))
        self.assertEqual({r.owner for r in result.records}, {"app.example.test"})
        self.assertEqual({r.value for r in result.records}, {"192.0.2.10", "2001:db8::10"})

    def test_all_documentation_address_ranges(self):
        for value in ("192.0.2.1", "198.51.100.1", "203.0.113.1"):
            self.assertEqual(ingest(envelope([row(value=value)])).status, "valid")
        self.assertEqual(ingest(envelope([row(rrtype="AAAA", value="2001:db8:ffff::1")])).status, "valid")

    def test_address_family_and_fixture_boundaries(self):
        for data in (row(value="2001:db8::1"), row(rrtype="AAAA", value="192.0.2.1")):
            self.rejection(envelope([data]), "address_family_mismatch")
        for value in ("127.0.0.1", "10.0.0.1", "8.8.8.8"):
            self.rejection(envelope([row(value=value)]), "outside_fixture_address_range")
        for value in ("::1", "::ffff:192.0.2.10", "2001:4860::1"):
            self.rejection(envelope([row(rrtype="AAAA", value=value)]), "outside_fixture_address_range")
        for value in ("192.000.2.1", "192.0.2.1/24", "2001:db8::1%eth0", "bad"):
            self.rejection(envelope([row(value=value)]), "invalid_address")

    def test_fixture_names_only(self):
        for name in ("example.com", "app.example.test.evil", "other.test", "notexample.test"):
            self.rejection(envelope([row(owner=name)]), "outside_fixture_namespace")
        for name in ("x..example.test", "x_.example.test", "-x.example.test", "xn--x.example.test",
                     "é.example.test", "https://example.test", "example.test..", "a.*.example.test",
                     "a" * 64 + ".example.test", ""):
            self.rejection(envelope([row(owner=name)]), "invalid_name")

    def test_explicit_wildcard_has_no_candidate(self):
        result = ingest(envelope([row(owner="*.example.test")]))
        self.assertEqual(result.records[0].classification, "explicit_wildcard")
        self.assertEqual(result.candidates, ())
        result = ingest(envelope([row(owner="*.example.test", rrtype="CNAME", value="app.example.test")]))
        self.assertEqual(result.candidates, ())

    def test_equal_answers_do_not_infer_wildcard(self):
        result = ingest(envelope([row(), row(owner="alt.example.test")]))
        self.assertEqual({r.classification for r in result.records}, {"literal"})
        self.assertEqual({c.value for c in result.candidates},
                         {"app.example.test", "alt.example.test", "192.0.2.10"})

    def test_wildcard_rdata_rejected(self):
        for rrtype in ("CNAME", "NS", "MX"):
            self.rejection(envelope([row(rrtype=rrtype, value="*.example.test",
                                         priority=1 if rrtype == "MX" else None)]), "invalid_name")

    def test_ttl_exact_boundary_and_zero(self):
        result = ingest(envelope([row(ttl=300), row(ttl=301), row(ttl=0)]))
        self.assertEqual({r.ttl: r.freshness for r in result.records},
                         {0:"stale", 300:"stale", 301:"within_ttl"})
        self.assertEqual({c.freshness for c in result.candidates}, {"mixed"})

    def test_stale_records_preserved_but_unreviewed(self):
        result = ingest(envelope([row(ttl=1)]))
        self.assertEqual(result.records[0].freshness, "stale")
        for candidate in result.candidates:
            self.assertEqual((candidate.freshness, candidate.review_state, candidate.authorization),
                             ("stale", "unreviewed", "not_authorized"))

    def test_candidate_identity_and_freshness_stability(self):
        a = ingest(envelope([row(ttl=300)]), as_of="2026-01-02T03:04:59Z")
        b = ingest(envelope([row(ttl=300)]))
        self.assertEqual(a.records[0].id, b.records[0].id)
        self.assertEqual([c.id for c in a.candidates], [c.id for c in b.candidates])
        self.assertEqual(a.records[0].freshness, "within_ttl")
        self.assertEqual(b.records[0].freshness, "stale")

    def test_invalid_ttl(self):
        for value in (True, 1.0, -1, 2**31, "300", None):
            self.rejection(envelope([row(ttl=value)]), "invalid_ttl")
        self.assertEqual(ingest(envelope([row(ttl=dns.MAX_TTL)])).status, "valid")

    def test_timestamp_and_future_record(self):
        for value in ("2026-02-30T00:00:00Z", "2026-01-02", 1, "2026-01-02T03:00:00+00:00"):
            self.rejection(envelope([row(observed_at=value)]), "invalid_timestamp")
        self.rejection(envelope([row(observed_at="2026-01-02T03:05:01Z")]), "future_record")
        self.rejection(FIX, "invalid_evaluation_time", "blocked", as_of="now")

    def test_mx_priority_and_txt_fixture(self):
        for value in (None, True, -1, 65536, "10"):
            self.rejection(envelope([row(rrtype="MX", value="mail.example.test", priority=value)]),
                           "invalid_priority")
        self.rejection(envelope([row(priority=1)]), "invalid_priority")
        self.rejection(envelope([row(rrtype="TXT", value="raw secret text")]), "invalid_txt_fixture")
        for value in (0, 65535):
            self.assertEqual(ingest(envelope([row(rrtype="MX", value="mail.example.test",
                                                   priority=value)])).status, "valid")

    def test_unsupported_record_types(self):
        for value in ("SOA", "PTR", "ANY", "a", None, []):
            self.rejection(envelope([row(rrtype=value)]), "unsupported_record_type")

    def test_canonical_duplicate_and_evidence_links(self):
        result = ingest(envelope([row(), row(owner="APP.EXAMPLE.TEST."), row(rrtype="AAAA", value="2001:db8::1")]))
        self.assertEqual((len(result.records), result.duplicates), (2, 1))
        owner = next(c for c in result.candidates if c.value == "app.example.test")
        self.assertEqual(owner.evidence_ids, tuple(sorted(r.id for r in result.records)))

    def test_deterministic_ordering_and_immutability(self):
        d = json.loads(FIX)
        d["records"].reverse()
        self.assertEqual(ingest(), ingest(json.dumps(d, sort_keys=True).encode()))
        with self.assertRaises(FrozenInstanceError):
            ingest().candidates[0].authorization = "authorized"

    def test_project_and_provenance_identity(self):
        a = ingest(envelope([row()]))
        b = ingest(envelope([row()], project_key=Q), project_key=Q)
        c = ingest(envelope([row()], source_ref="fixture-dns-other"))
        self.assertNotEqual(a.records[0].id, b.records[0].id)
        self.assertNotEqual(a.records[0].id, c.records[0].id)
        self.assertTrue(set(x.id for x in a.candidates).isdisjoint(x.id for x in b.candidates))
        self.assertEqual([x.id for x in a.candidates], [x.id for x in c.candidates])

    def test_candidates_never_grant_scope_even_existing_policy(self):
        policy = scope.evaluate(POLICY, target="https://app.example.test/public",
                                mode=dns.MODE, method="GET", as_of=NOW)
        self.assertTrue(policy.fixture_eligible)
        result = ingest()
        self.assertTrue(all(c.authorization == "not_authorized" and c.review_state == "unreviewed"
                            for c in result.candidates))
        denied = scope.evaluate(POLICY, target="https://alias.example.test/public",
                                mode=dns.MODE, method="GET", as_of=NOW)
        self.assertFalse(denied.fixture_eligible)

    def test_invalid_context_and_schema(self):
        for raw, reason in ((envelope(version=True), "unsupported_version"),
                            (envelope(version=2), "unsupported_version"),
                            (envelope(project_key=Q), "context_mismatch"),
                            (envelope(mode="authorized_active"), "context_mismatch"),
                            (envelope(source_ref="real-provider"), "invalid_source"),
                            (envelope(extra="secret"), "invalid_fields"),
                            (json.dumps({**json.loads(envelope()), "records": "x"}).encode(), "invalid_records")):
            self.rejection(raw, reason)
        self.rejection(FIX, "mode_not_eligible", "blocked", mode="authorized_active")
        self.rejection(FIX, "invalid_project", "blocked", project_key="example.test")

    def test_malformed_batch_no_partial_records(self):
        self.rejection(envelope([row(), row(value="bad")]), "invalid_address")
        self.rejection(envelope([row(extra="raw")]), "invalid_fields")
        for raw in (b"", b"\xff", b"{} trailing", b"[" * 3000, b'{"version":NaN}'):
            self.rejection(raw, "invalid_json")
        self.rejection(b'{"version":1,"version":2}', "duplicate_field")
        self.rejection("not bytes", "invalid_input_type")

    def test_exact_byte_limit_and_record_limit(self):
        raw = envelope()
        padded = raw + b" " * (dns.MAX_BYTES - len(raw))
        self.assertEqual(ingest(padded), dns.Inventory("empty", "no_records"))
        self.rejection(padded + b" ", "input_limit", "oversized")
        self.assertEqual(ingest(envelope([row()] * dns.MAX_RECORDS)).duplicates, dns.MAX_RECORDS - 1)
        self.rejection(envelope([row()] * (dns.MAX_RECORDS + 1)), "record_limit", "oversized")

    def test_redacted_rejection_and_no_network_or_scope_dispatch(self):
        with patch.object(socket, "socket", side_effect=AssertionError), \
                patch.object(socket, "getaddrinfo", side_effect=AssertionError), \
                patch.object(socket, "gethostbyname", side_effect=AssertionError), \
                patch.object(subprocess, "Popen", side_effect=AssertionError), \
                patch.object(scope, "evaluate", side_effect=AssertionError):
            self.assertEqual(ingest().status, "valid")
            result = ingest(envelope([row(value="SECRET_MARKER")]))
            self.assertEqual(result, dns.Inventory("malformed", "invalid_address"))
            self.assertNotIn("SECRET_MARKER", repr(result))


if __name__ == "__main__":
    unittest.main()
