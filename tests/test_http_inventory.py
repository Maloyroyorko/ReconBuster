"""M12 HTTP/edge metadata fixtures; no actual HTTP or fingerprinting."""

from dataclasses import FrozenInstanceError, replace
import json
from pathlib import Path
import socket
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from reconbuster import http_inventory as http, routing, scope

P = "fixture-project-alpha"
Q = "fixture-project-beta"
NOW = "2026-01-02T03:05:00Z"
APP = "fixture-app"
FIX = ROOT / "tests/fixtures/http"
RAW = (FIX / "metadata.json").read_bytes()
REDIRECT = (FIX / "redirect.json").read_bytes()
DIRECT = (ROOT / "tests/fixtures/routing/direct.json").read_text()
REQUIRED = (ROOT / "tests/fixtures/routing/required.json").read_text()
POLICY = (ROOT / "tests/fixtures/scope/policy.json").read_text()
ROUTE = routing.FixtureRoute(routing.DIRECT, None, None, None, "success")


def envelope(**fields):
    obj = json.loads(RAW)
    obj.update(fields)
    return json.dumps(obj).encode()


def metadata(**fields):
    obj = json.loads(RAW)
    obj["data"].update(fields)
    return json.dumps(obj).encode()


def hint(kind="cdn", provider="fixture-provider-alpha", source="fixture_header_tag"):
    return dict(kind=kind, provider=provider, source=source)


def inspect(raw=RAW, **fields):
    opts = dict(target_id=APP, project_key=P, mode=http.MODE, as_of=NOW,
                policy_text=POLICY, route_config=DIRECT, routes=(ROUTE,))
    opts.update(fields)
    return http.inspect(raw, **opts)


class HTTPInventory(unittest.TestCase):
    def rejected(self, raw, reason, status="malformed", **fields):
        self.assertEqual(inspect(raw, **fields), http.Inventory(status, reason))

    def test_golden_http_metadata(self):
        r = inspect()
        self.assertEqual((r.status, r.reason, r.redirect_state), ("accepted", "http_metadata", "not_redirect"))
        self.assertEqual((r.metadata.target_id, r.metadata.status_code, r.metadata.status_class),
                         (APP, 200, "success"))
        self.assertEqual(r.metadata.content_length, 128)
        self.assertEqual(dict(r.metadata.headers)["content-security-policy"], "present")
        self.assertEqual(dict(r.metadata.headers)["strict-transport-security"], "absent")

    def test_status_classes_and_non_redirect_304(self):
        for code, expected in ((200, "success"), (204, "success"), (299, "success"),
                               (300, "redirection"), (304, "redirection"), (399, "redirection"),
                               (400, "client_error"), (404, "client_error"), (429, "client_error"),
                               (500, "server_error"), (599, "server_error")):
            r = inspect(metadata(status_code=code))
            self.assertEqual((r.status, r.metadata.status_class, r.redirect_state), ("accepted", expected, "not_redirect"))

    def test_redirect_codes_eligible_but_never_followed(self):
        for code in http.REDIRECT_CODES:
            with patch.object(routing, "evaluate_fixture", wraps=routing.evaluate_fixture) as route, \
                    patch.object(scope, "evaluate", wraps=scope.evaluate) as decision:
                r = inspect(metadata(status_code=code, redirect_target=APP))
                self.assertEqual((r.status, r.redirect_state, r.redirect_target_id),
                                 ("accepted", "eligible_not_followed", APP))
                self.assertEqual(route.call_count, 1)  # origin only
                self.assertEqual(decision.call_count, 3)  # origin twice plus redirect

    def test_redirect_off_scope_origin_metadata_retained_destination_redacted(self):
        for target in ("fixture-private", "fixture-alias", "fixture-blocked"):
            r = inspect(metadata(status_code=302, redirect_target=target))
            self.assertEqual((r.status, r.reason, r.redirect_state, r.redirect_target_id),
                             ("blocked", "redirect_not_eligible", "off_scope", None))
            self.assertEqual(r.metadata.status_code, 302)
            self.assertNotIn(target, repr(r))
        self.assertEqual(inspect(REDIRECT).redirect_state, "off_scope")

    def test_redirect_original_method_used_conservatively(self):
        # IPv6 fixture permits GET, not the origin HEAD method.
        r = inspect(metadata(status_code=303, redirect_target="fixture-ipv6"))
        self.assertEqual((r.status, r.redirect_state), ("blocked", "off_scope"))

    def test_unknown_missing_redirect_destination(self):
        for target in ("https://outside.example.test", "RAW_SECRET_MARKER", "", None):
            r = inspect(metadata(status_code=301, redirect_target=target))
            self.assertEqual(r.status, "blocked")
            self.assertEqual(r.redirect_state, "missing_destination" if target is None else "unknown_destination")
            self.assertIsNone(r.redirect_target_id)
            if target:
                self.assertNotIn(target, repr(r))

    def test_invalid_status_code_and_unexpected_redirect(self):
        for code in (True, 1.0, 199, 600, "200", None):
            self.rejected(metadata(status_code=code), "invalid_status_code")
        for code in (200, 304, 400):
            self.rejected(metadata(status_code=code, redirect_target=APP), "unexpected_redirect")
        for target in ([], 1, "x" * 257):
            self.rejected(metadata(status_code=302, redirect_target=target), "invalid_redirect")

    def test_origin_exclusions_before_route_or_payload(self):
        for target in ("fixture-private", "fixture-alias", "fixture-blocked"):
            with patch.object(routing, "evaluate_fixture", side_effect=AssertionError):
                self.rejected(b"invalid", "scope_not_eligible", "blocked", target_id=target)
        self.rejected(b"", "unknown_target", "blocked", target_id="https://example.com")

    def test_missing_expired_invalid_policy(self):
        for context in ({"policy_text": None}, {"policy_text": "{}"},
                        {"as_of": "2027-01-01T00:00:00Z"}, {"as_of": "2025-01-01T00:00:00Z"}):
            self.rejected(b"invalid", "scope_not_eligible", "blocked", **context)

    def test_route_failure_blocks_even_valid_response(self):
        for context in ({"route_config": None}, {"routes": ()},
                        {"routes": (replace(ROUTE, outcome="timeout"),)},
                        {"route_config": REQUIRED, "routes": (ROUTE,)}):
            self.rejected(RAW, "route_not_eligible", "blocked", **context)

    def test_eligible_required_route_fixture(self):
        required = routing.FixtureRoute(routing.REQUIRED, "fixture-route-approved",
                                        "https", "fixture-credential-example", "success")
        self.assertEqual(inspect(route_config=REQUIRED, routes=(ROUTE, required)).status, "accepted")

    def test_documentation_ipv4_ipv6_origins(self):
        for target in ("fixture-ipv4","fixture-ipv6"):
            self.assertEqual(inspect(envelope(target_id=target), target_id=target).status, "accepted")

    def test_headers_exact_presence_contract_no_values(self):
        headers = json.loads(RAW)["data"]["headers"]
        for state in ("present","absent","unknown"):
            self.assertEqual(inspect(metadata(headers={**headers,"referrer-policy":state})).status, "accepted")
        self.rejected(metadata(headers={**headers,"content-security-policy":"default-src 'self'"}), "invalid_header_state")
        self.rejected(metadata(headers={**headers,"set-cookie":"raw"}), "invalid_fields")
        headers.pop("referrer-policy")
        self.rejected(metadata(headers=headers), "invalid_fields")

    def test_content_metadata_bounds_and_time(self):
        for value in (True, 1.0, -1, 2**31, "1"):
            self.rejected(metadata(content_length=value), "invalid_content_length")
        for value in (None, 0, http.MAX_CONTENT_LENGTH):
            self.assertEqual(inspect(metadata(content_length=value)).status, "accepted")
        self.rejected(metadata(content_kind="application/raw"), "invalid_content_kind")
        self.rejected(metadata(observed_at="2026-01-02T03:05:01Z"), "future_record")
        self.rejected(metadata(observed_at="bad"), "invalid_timestamp")
        self.rejected(metadata(source_ref="raw-provider"), "invalid_source")

    def test_missing_hints_unknown_not_negative_finding(self):
        r = inspect(metadata(edge_hints=[]))
        self.assertEqual({i.kind for i in r.metadata.indicators}, set(http.EDGE_KINDS))
        self.assertTrue(all(i.conclusion == "unknown" and not i.providers for i in r.metadata.indicators))

    def test_all_edge_categories_unverified_even_multiple_evidence(self):
        hints = [hint(kind=kind, source=source) for kind in http.EDGE_KINDS for source in http.HINT_SOURCES]
        r = inspect(metadata(edge_hints=hints))
        self.assertTrue(all(i.conclusion == "unverified_hint" and len(i.evidence)==2 for i in r.metadata.indicators))

    def test_conflicting_provider_hints_ambiguous_and_deduplicated(self):
        hints = [hint(), hint(provider="fixture-provider-beta"), hint()]
        r = inspect(metadata(edge_hints=hints))
        cdn = next(i for i in r.metadata.indicators if i.kind=="cdn")
        self.assertEqual((cdn.conclusion, cdn.providers, r.metadata.duplicate_hints),
                         ("ambiguous", ("fixture-provider-alpha","fixture-provider-beta"), 1))
        self.assertEqual(r, inspect(metadata(edge_hints=hints[::-1])))

    def test_no_real_vendor_signatures_or_payload_fields(self):
        for data, reason in ((hint(provider="Cloudflare"),"invalid_hint_provider"),
                             (hint(kind="exploit"),"invalid_hint_kind"),
                             (hint(source="raw-header"),"invalid_hint_source"),
                             ({**hint(),"value":"RAW_SECRET_MARKER"},"invalid_fields")):
            self.rejected(metadata(edge_hints=[data]), reason)
        for key in ("body", "raw_headers", "origin_ip", "waf_bypass", "banner", "cookies"):
            self.rejected(metadata(**{key:"RAW_SECRET_MARKER"}), "invalid_fields")

    def test_hint_count_bounds(self):
        self.assertEqual(inspect(metadata(edge_hints=[hint()]*http.MAX_HINTS)).metadata.duplicate_hints,
                         http.MAX_HINTS-1)
        self.rejected(metadata(edge_hints=[hint()]*(http.MAX_HINTS+1)), "hint_limit", "oversized")
        self.rejected(metadata(edge_hints=None), "invalid_hints")

    def test_mock_failure_states(self):
        for status in http.FAILURES:
            self.rejected(envelope(status=status,data=None), "fixture_"+status, "failed")
            self.rejected(envelope(status=status),"failure_with_data")

    def test_context_and_version_validation(self):
        for fields, reason in (({"version":True},"unsupported_version"), ({"version":2},"unsupported_version"),
                               ({"project_key":Q},"context_mismatch"), ({"target_id":"fixture-ipv4"},"context_mismatch"),
                               ({"mode":"authorized_active"},"context_mismatch"), ({"status":"bad"},"invalid_status")):
            self.rejected(envelope(**fields),reason)
        self.rejected(RAW,"mode_not_eligible","blocked",mode="authorized_active")
        self.rejected(RAW,"invalid_project","blocked",project_key="example.com")
        self.rejected(RAW,"invalid_evaluation_time","blocked",as_of="now")

    def test_malformed_atomic_and_byte_limits(self):
        for raw in (b"",b"\xff",b"{} trailing",b'{"x":NaN}',b"["*3000):
            self.rejected(raw,"invalid_json")
        self.rejected(b'{"version":1,"version":2}',"duplicate_field")
        self.rejected("not bytes","invalid_input_type")
        padded = RAW + b" "*(http.MAX_BYTES-len(RAW))
        self.assertEqual(inspect(padded).status,"accepted")
        self.rejected(padded+b" ","response_limit","oversized")

    def test_no_socket_dns_subprocess_or_follow(self):
        with patch.object(socket,"socket",side_effect=AssertionError), \
                patch.object(socket,"getaddrinfo",side_effect=AssertionError), \
                patch.object(subprocess,"Popen",side_effect=AssertionError):
            self.assertEqual(inspect().status,"accepted")
            self.assertEqual(inspect(metadata(status_code=302,redirect_target=APP)).redirect_state,"eligible_not_followed")
            self.assertEqual(inspect(REDIRECT).status,"blocked")

    def test_deterministic_immutable_result(self):
        self.assertEqual(inspect(),inspect(json.dumps(json.loads(RAW),sort_keys=True).encode()))
        with self.assertRaises(FrozenInstanceError):
            inspect().metadata.status_code=500


if __name__=="__main__":
    unittest.main()
