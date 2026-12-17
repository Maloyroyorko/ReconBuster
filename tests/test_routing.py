"""M08: controlled in-process route fixtures, no actual proxy transport."""

from dataclasses import FrozenInstanceError, replace
import contextlib
import io
import json
import logging
import os
from pathlib import Path
import socket
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from reconbuster import routing as rt, adapters

FIX = ROOT / "tests/fixtures/routing"
DISABLED = (FIX / "disabled.json").read_text()
DIRECT = (FIX / "direct.json").read_text()
REQUIRED = (FIX / "required.json").read_text()
POLICY = (ROOT / "tests/fixtures/scope/policy.json").read_text()
TARGET = "https://app.example.test/public"
TIME = "2026-06-01T00:00:00Z"
ROUTE_ID = "fixture-route-approved"
CREF = "fixture-credential-example"
D = rt.FixtureRoute(rt.DIRECT, None, None, None, "success")
P = rt.FixtureRoute(rt.REQUIRED, ROUTE_ID, "https", CREF, "success")


def change(text=REQUIRED, **fields):
    obj = json.loads(text)
    obj.update(fields)
    return json.dumps(obj)


def route(**fields):
    obj = json.loads(REQUIRED)
    obj["route"].update(fields)
    return json.dumps(obj)


def evaluate(config=REQUIRED, fixtures=(D, P), **kwargs):
    context = dict(policy_text=POLICY, capability_id="fixture-metadata",
                   target=TARGET, method="GET", mode=rt.MODE,
                   as_of=TIME, fixtures=fixtures)
    context.update(kwargs)
    return rt.evaluate_fixture(config, **context)


class RoutingPolicy(unittest.TestCase):
    def check(self, result, status, reason, attempts=()):
        self.assertEqual(result, rt.RouteDecision(status, reason, attempts))

    def blocked(self, config, reason, attempts=(), **context):
        self.check(evaluate(config, **context), "blocked", reason, attempts)

    def test_default_disabled_even_with_available_routes(self):
        for value in (None, DISABLED):
            self.blocked(value, "routing_disabled")

    def test_explicit_direct_fixture(self):
        self.check(evaluate(DIRECT), "fixture_success", "fixture_route_matched", (rt.DIRECT,))

    def test_required_proxy_fixture(self):
        self.check(evaluate(), "fixture_success", "fixture_route_matched", (rt.REQUIRED,))

    def test_all_protocol_labels_and_no_live_transport(self):
        for protocol in rt.PROTOCOLS:
            result = evaluate(route(protocol=protocol), fixtures=(D, replace(P, protocol=protocol)))
            self.check(result, "fixture_success", "fixture_route_matched", (rt.REQUIRED,))

    def test_required_failure_never_uses_available_direct(self):
        for outcome in ("unavailable", "timeout", "tls_failed", "auth_failed"):
            self.blocked(REQUIRED, "route_" + outcome, (rt.REQUIRED,),
                         fixtures=(D, replace(P, outcome=outcome)))

    def test_missing_route_does_not_fallback(self):
        for fixtures in ((), (D,), (D, replace(P, route_id="fixture-route-other")),
                         (D, replace(P, protocol="http"))):
            self.blocked(REQUIRED, "route_unavailable", (rt.REQUIRED,), fixtures=fixtures)

    def test_explicit_direct_never_uses_proxy(self):
        self.blocked(DIRECT, "route_unavailable", (rt.DIRECT,), fixtures=(P,))
        self.blocked(DIRECT, "route_tls_failed", (rt.DIRECT,), fixtures=(replace(D, outcome="tls_failed"), P))

    def test_credential_reference_mismatch_blocks(self):
        for ref in (None, "fixture-credential-other"):
            self.blocked(REQUIRED, "credential_reference_mismatch", (rt.REQUIRED,),
                         fixtures=(D, replace(P, credential_ref=ref)))

    def test_reference_optional_only_if_both_sides_equal(self):
        self.check(evaluate(route(credential_ref=None), fixtures=(D, replace(P, credential_ref=None))),
                   "fixture_success", "fixture_route_matched", (rt.REQUIRED,))
        self.blocked(route(credential_ref=None), "credential_reference_mismatch", (rt.REQUIRED,))

    def test_approval_requires_exact_true(self):
        for value in (False, None, 1, "true"):
            self.blocked(route(owner_approved=value), "invalid_configuration")

    def test_tls_verification_cannot_be_disabled(self):
        for text in (DIRECT, REQUIRED, DISABLED):
            for value in (False, None, 1, "true"):
                self.blocked(change(text, verify_tls=value), "invalid_configuration")

    def test_invalid_version_mode_and_routing(self):
        for value in (True, 1.0, "1", 2, None):
            self.blocked(change(version=value), "invalid_configuration")
        for value in ("public_provider", "authorized_active", [], None):
            self.blocked(change(mode=value), "invalid_configuration")
        for value in ("automatic", "fallback", "direct", "proxy", [], None):
            self.blocked(change(routing=value), "invalid_configuration")

    def test_real_urls_addresses_secrets_and_unsupported_schemes_rejected(self):
        for value in ("http://user:pass@proxy.example.test:8080", "192.0.2.3",
                      "fixture-route-", "../fixture-route-a", "fixture-route-a/b"):
            self.blocked(route(id=value), "invalid_configuration")
        for value in ("socks4", "ftp", "HTTPS", "", None):
            self.blocked(route(protocol=value), "invalid_configuration")
        for value in ("password", "https://user:pass@proxy.example.test", "ENV:PROXY_SECRET"):
            self.blocked(route(credential_ref=value), "invalid_configuration")

    def test_invalid_keys_duplicates_missing_and_lists(self):
        for text in ("[]", "{}", '{"version":1,"version":1}', '{"version":NaN}',
                     "{", change(extra="unused"), route(password="raw-placeholder"),
                     change(route=[json.loads(REQUIRED)["route"]]), change(route=None),
                     change(DIRECT, route=json.loads(REQUIRED)["route"])):
            self.blocked(text, "invalid_configuration")
        obj = json.loads(REQUIRED)
        del obj["route"]["owner_approved"]
        self.blocked(json.dumps(obj), "invalid_configuration")

    def test_bounded_config_and_type(self):
        for value in (b"{}", [], 1, " " * (rt.MAX_CONFIG_CHARS + 1), "[" * 3000):
            self.blocked(value, "invalid_configuration")
        padded = DIRECT + " " * (rt.MAX_CONFIG_CHARS - len(DIRECT))
        self.check(evaluate(padded), "fixture_success", "fixture_route_matched", (rt.DIRECT,))
        self.blocked(padded + " ", "invalid_configuration")

    def test_scope_rechecked_before_mock_route(self):
        for context in (
                {"target": "https://other.example.test/public"},
                {"target": TARGET + "/private"},
                {"target": TARGET + "?secret=placeholder"},
                {"policy_text": None},
                {"policy_text": "{}"},
                {"method": "POST"},
                {"as_of": "2027-01-01T00:00:00Z"},
                {"as_of": "2025-01-01T00:00:00Z"},
                {"as_of": "invalid"}):
            self.blocked(REQUIRED, "scope_not_eligible", **context)

    def test_scope_is_evaluated_fresh_for_every_decision(self):
        with patch.object(rt.scope, "evaluate", wraps=rt.scope.evaluate) as decision:
            self.assertEqual(evaluate().status, "fixture_success")
            self.assertEqual(evaluate(as_of="2027-01-01T00:00:00Z").status, "blocked")
            self.assertEqual(decision.call_count, 2)

    def test_all_m07_capabilities_only_in_fixture_mode(self):
        for capability in adapters.REGISTRY:
            self.assertEqual(evaluate(capability_id=capability).status, "fixture_success")
        for capability in ("unknown", "nmap", None, []):
            self.blocked(REQUIRED, "capability_not_eligible", capability_id=capability)
        for mode in (*adapters.DEFERRED_MODES, None, []):
            self.blocked(REQUIRED, "mode_not_eligible", mode=mode)

    def test_malformed_or_ambiguous_fixture_table_blocks(self):
        for fixtures in ([D, P], (P, P), (D, D), (object(),), (replace(P, outcome="raw error"),),
                         (replace(P, protocol="ftp"),), (replace(P, route_id="real.example.test"),),
                         (replace(P, credential_ref="raw"),), (replace(D, credential_ref=CREF),),
                         (replace(D, outcome="auth_failed"),), (P,) * (rt.MAX_FIXTURES + 1)):
            self.blocked(REQUIRED, "invalid_route_fixture", fixtures=fixtures)

    def test_scope_block_precedes_route_fixture_processing(self):
        self.blocked(REQUIRED, "scope_not_eligible", fixtures=(object(),), method="POST")
        self.blocked(DISABLED, "routing_disabled", fixtures=(object(),), method="POST")

    def test_result_fixed_codes_no_target_reference_or_config_logs(self):
        output, error, messages = io.StringIO(), io.StringIO(), io.StringIO()
        handler = logging.StreamHandler(messages)
        root = logging.getLogger()
        root.addHandler(handler)
        try:
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(error):
                results = [evaluate(), evaluate(fixtures=(D, replace(P, outcome="auth_failed"))),
                           evaluate(route(credential_ref="RAW_SECRET_MARKER")),
                           evaluate(target=TARGET + "?RAW_SECRET_MARKER")]
        finally:
            root.removeHandler(handler)
        combined = repr(results) + repr(P) + output.getvalue() + error.getvalue() + messages.getvalue()
        for marker in (ROUTE_ID, CREF, TARGET, "RAW_SECRET_MARKER"):
            self.assertNotIn(marker, combined)
        self.assertEqual(output.getvalue() + error.getvalue() + messages.getvalue(), "")

    def test_ambient_proxy_and_secret_environment_ignored(self):
        with patch.dict(os.environ, {
            "HTTP_PROXY": "http://synthetic:placeholder@proxy.example.test",
            "HTTPS_PROXY": "http://synthetic:placeholder@proxy.example.test",
            "ALL_PROXY": "socks5://proxy.example.test",
            "NO_PROXY": "*", "PROXY_SECRET": "RAW_SECRET_MARKER"
        }):
            self.blocked(None, "routing_disabled")
            self.blocked(REQUIRED, "route_unavailable", (rt.REQUIRED,), fixtures=(D,))
            self.assertEqual(evaluate().status, "fixture_success")

    def test_offline_no_socket_dns_subprocess_or_environment_read(self):
        with patch.object(socket, "socket", side_effect=AssertionError), \
                patch.object(socket, "getaddrinfo", side_effect=AssertionError), \
                patch.object(subprocess, "Popen", side_effect=AssertionError), \
                patch.object(os, "getenv", side_effect=AssertionError):
            self.assertEqual(evaluate().status, "fixture_success")
            self.blocked(REQUIRED, "route_timeout", (rt.REQUIRED,), fixtures=(D, replace(P, outcome="timeout")))

    def test_deterministic_immutable_results(self):
        result = evaluate()
        self.assertEqual(result, evaluate(fixtures=(P, D)))
        self.assertEqual(result, evaluate(json.dumps(json.loads(REQUIRED), sort_keys=True)))
        with self.assertRaises(FrozenInstanceError):
            result.reason = "changed"


if __name__ == "__main__":
    unittest.main()
