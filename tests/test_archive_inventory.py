"""M13 controlled offline archive capture/URL inventory regression tests."""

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
from reconbuster import archive_inventory as archive, scope, routing

P = "fixture-project-alpha"
Q = "fixture-project-beta"
NOW = "2026-01-02T03:05:00Z"
URL = "https://app.example.test/public"
FIX = (ROOT / "tests/fixtures/archive/inventory.json").read_bytes()


def capture(**fields):
    d = dict(url=URL, source_kind="archive", source_ref="fixture-archive-one",
             observed_at="2025-01-02T00:00:00Z")
    d.update(fields)
    return d


def envelope(records=(), **fields):
    d = dict(version=1, mode=archive.MODE, project_key=P, records=list(records))
    d.update(fields)
    return json.dumps(d).encode()


def ingest(raw=FIX, **fields):
    opts = dict(project_key=P, mode=archive.MODE, as_of=NOW)
    opts.update(fields)
    return archive.ingest(raw, **opts)


class ArchiveInventory(unittest.TestCase):
    def rejected(self, raw, reason, status="malformed", **fields):
        self.assertEqual(ingest(raw, **fields), archive.Inventory(status, reason))

    def test_golden_inventory_and_evidence(self):
        r = ingest()
        self.assertEqual((r.status, len(r.urls), len(r.captures), r.duplicates), ("accepted",4,5,1))
        root = next(item for item in r.urls if item.normalized_url == URL)
        self.assertEqual(root.temporal_coverage, "mixed")
        self.assertEqual(len(root.capture_ids),2)
        self.assertTrue(all(i.authorization=="not_authorized" for i in r.urls))

    def test_case_default_port_and_root_normalization(self):
        for inputs, normalized in [
            (["HTTPS://APP.Example.Test:443/public", URL],URL),
            (["HTTP://EXAMPLE.TEST:80", "http://example.test/"],"http://example.test/")]:
            r=ingest(envelope([capture(url=u) for u in inputs]))
            self.assertEqual((len(r.urls),r.duplicates,r.urls[0].normalized_url),(1,1,normalized))

    def test_scheme_and_port_variations_preserved(self):
        urls=[URL,"http://app.example.test/public","https://app.example.test:8443/public",
              "https://app.example.test:80/public","http://app.example.test:443/public"]
        r=ingest(envelope([capture(url=u) for u in urls]))
        self.assertEqual({x.normalized_url for x in r.urls},set(urls))

    def test_path_case_trailing_slash_and_segment_variation_preserved(self):
        urls=[URL,URL+"/",URL+"/Page",URL+"/page",URL+"/a.b",URL+"/a-b"]
        self.assertEqual(len(ingest(envelope([capture(url=u) for u in urls])).urls),len(urls))

    def test_query_order_duplicate_keys_and_empty_values_preserved(self):
        urls=[URL,URL+"?fixture-x=",URL+"?fixture-x=fixture-one",
              URL+"?fixture-x=fixture-one&fixture-x=fixture-one",
              URL+"?fixture-x=fixture-one&fixture-x=fixture-two",
              URL+"?fixture-x=fixture-two&fixture-x=fixture-one",
              URL+"?fixture-y=fixture-one&fixture-x=fixture-one"]
        r=ingest(envelope([capture(url=u) for u in urls]))
        self.assertEqual({x.normalized_url for x in r.urls},set(urls))

    def test_archive_never_promoted_by_recency(self):
        r=ingest(envelope([capture(observed_at=NOW)]))
        self.assertEqual(r.captures[0].temporal_status,"historical")
        self.assertEqual(r.urls[0].temporal_coverage,"historical_only")

    def test_current_fixture_only_not_live_confirmation(self):
        r=ingest(envelope([capture(source_kind="current_fixture")]))
        self.assertEqual(r.captures[0].temporal_status,"current_fixture")
        self.assertEqual(r.urls[0].temporal_coverage,"current_fixture_only")
        self.assertEqual(r.urls[0].authorization,"not_authorized")

    def test_provenance_time_and_kind_are_distinct_captures(self):
        r=ingest(envelope([capture(),capture(source_ref="fixture-other"),
                           capture(observed_at="2025-01-03T00:00:00Z"),
                           capture(source_kind="current_fixture")]))
        self.assertEqual((len(r.urls),len(r.captures),r.duplicates),(1,4,0))
        self.assertEqual(r.urls[0].capture_ids,tuple(sorted(c.id for c in r.captures)))

    def test_project_isolation_and_stable_ids(self):
        a=ingest(envelope([capture()]))
        b=ingest(envelope([capture()],project_key=Q),project_key=Q)
        self.assertNotEqual(a.urls[0].id,b.urls[0].id)
        self.assertNotEqual(a.captures[0].id,b.captures[0].id)
        self.assertEqual(a,ingest(envelope([capture()]),as_of="2026-01-03T00:00:00Z"))

    def test_outside_fixture_hosts_rejected(self):
        for host in ("example.com","other.example.test","app.example.test.evil","127.0.0.1","example.test."):
            self.rejected(envelope([capture(url=f"https://{host}/public")]),"outside_fixture_namespace")

    def test_ambiguous_url_syntax_and_credentials_rejected(self):
        for url in ("ftp://example.test/","https://user:pass@app.example.test/",
                    "https://app.example.test:0443/public","https://app.example.test?",
                    "https://app.example.test/\n","https://app.example.test\t",
                    "https://[2001:db8::1]/","/public","https://é.example.test/","x"*1025):
            r=ingest(envelope([capture(url=url)]))
            self.assertEqual(r.status,"malformed")
            self.assertEqual(r.urls,())

    def test_invalid_path_no_ambiguous_normalization(self):
        for path in ("/../public","/./public","//public","/public//","/public#frag",
                     "/%2e%2e/public","/public\\other","/path with space","/"+("a"*65)):
            self.rejected(envelope([capture(url="https://app.example.test"+path)]),"invalid_path")

    def test_query_secret_or_unsupported_syntax_rejected(self):
        for query in ("password=RAW_SECRET_MARKER","fixture-key=RAW_SECRET_MARKER",
                      "fixture-key","fixture-key=fixture-one=fixture-two","fixture-key=fixture-one&",
                      "fixture-key=fixture-one#fragment","fixture-key=fixture-%31","fixture-key=fixture-one;fixture-x=fixture-two"):
            r=ingest(envelope([capture(url=URL+"?"+query)]))
            self.assertEqual((r.status,r.reason,r.captures),("malformed","invalid_query",()))
            self.assertNotIn("RAW_SECRET_MARKER",repr(r))

    def test_query_field_limit(self):
        pair="fixture-x=fixture-y"
        raw=lambda n:envelope([capture(url=URL+"?"+"&".join([pair]*n))])
        self.assertEqual(ingest(raw(archive.MAX_QUERY_FIELDS)).status,"accepted")
        self.rejected(raw(archive.MAX_QUERY_FIELDS+1),"query_limit","oversized")

    def test_unsupported_port(self):
        for port in (1,22,65536,8080):
            self.rejected(envelope([capture(url=f"https://app.example.test:{port}/")]),"unsupported_fixture_port")

    def test_invalid_provenance_and_future_capture(self):
        for row,reason in ((capture(source_kind="live"),"invalid_source_kind"),
                           (capture(source_ref="actual-provider"),"invalid_source"),
                           (capture(observed_at="2026-02-30T00:00:00Z"),"invalid_timestamp"),
                           (capture(observed_at="2026-01-02T03:05:01Z"),"future_capture")):
            self.rejected(envelope([row]),reason)
        self.rejected(FIX,"invalid_evaluation_time","blocked",as_of="now")

    def test_context_and_schema_reject(self):
        for raw,reason in ((envelope(version=True),"unsupported_version"),
                           (envelope(version=2),"unsupported_version"),
                           (envelope(project_key=Q),"context_mismatch"),
                           (envelope(mode="public_provider"),"context_mismatch"),
                           (envelope(extra="raw"),"invalid_fields"),
                           (envelope([capture(extra="raw")]),"invalid_fields"),
                           (json.dumps({**json.loads(envelope()),"records":"x"}).encode(),"invalid_records")):
            self.rejected(raw,reason)
        self.rejected(FIX,"mode_not_eligible","blocked",mode="authorized_active")
        self.rejected(FIX,"invalid_project","blocked",project_key="example.com")

    def test_invalid_batch_is_atomic_and_redacted(self):
        r=ingest(envelope([capture(),capture(url="https://example.com/RAW_SECRET_MARKER")]))
        self.assertEqual(r,archive.Inventory("malformed","outside_fixture_namespace"))
        self.assertNotIn("RAW_SECRET_MARKER",repr(r))

    def test_invalid_json_and_byte_type(self):
        for raw in (b"",b"\xff",b"{} trailing",b'{"x":NaN}',b"["*3000):
            self.rejected(raw,"invalid_json")
        self.rejected(b'{"version":1,"version":2}',"duplicate_field")
        self.rejected("not bytes","invalid_input_type")

    def test_limits_and_empty(self):
        raw=envelope()
        exact=raw+b" "*(archive.MAX_BYTES-len(raw))
        self.assertEqual(ingest(exact),archive.Inventory("empty","no_records"))
        self.rejected(exact+b" ","input_limit","oversized")
        r=ingest(envelope([capture()]*archive.MAX_RECORDS))
        self.assertEqual((len(r.captures),r.duplicates),(1,archive.MAX_RECORDS-1))
        self.rejected(envelope([capture()]*(archive.MAX_RECORDS+1)),"record_limit","oversized")

    def test_deterministic_immutable_sorted_output(self):
        d=json.loads(FIX)
        d["records"].reverse()
        r=ingest()
        self.assertEqual(r,ingest(json.dumps(d,sort_keys=True).encode()))
        self.assertEqual([x.id for x in r.urls],sorted(x.id for x in r.urls))
        self.assertEqual([x.id for x in r.captures],sorted(x.id for x in r.captures))
        with self.assertRaises(FrozenInstanceError):
            r.urls[0].authorization="authorized"

    def test_archive_import_does_not_call_scope_route_or_network(self):
        with patch.object(socket,"socket",side_effect=AssertionError), \
                patch.object(socket,"getaddrinfo",side_effect=AssertionError), \
                patch.object(subprocess,"Popen",side_effect=AssertionError), \
                patch.object(scope,"evaluate",side_effect=AssertionError), \
                patch.object(routing,"evaluate_fixture",side_effect=AssertionError):
            self.assertEqual(ingest().status,"accepted")
            self.assertTrue(all(x.review_state=="unreviewed" for x in ingest().urls))


if __name__=="__main__":
    unittest.main()
