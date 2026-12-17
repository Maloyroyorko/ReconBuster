"""M11 controlled local fixture plan, authorization and budget tests."""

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
from reconbuster import service_observations as obs, routing, scope

P = "fixture-project-alpha"
Q = "fixture-project-beta"
NOW = "2026-01-02T03:05:00Z"
APP = "fixture-app"
DNS = obs.Request(APP, "dns")
SERVICE = obs.Request(APP, "service")
FIX = ROOT / "tests/fixtures/service"
DNS_RAW = (FIX / "dns.json").read_bytes()
SERVICE_RAW = (FIX / "service.json").read_bytes()
D = obs.FixtureResponse(APP, "dns", DNS_RAW)
S = obs.FixtureResponse(APP, "service", SERVICE_RAW)
DIRECT = (ROOT / "tests/fixtures/routing/direct.json").read_text()
REQUIRED = (ROOT / "tests/fixtures/routing/required.json").read_text()
POLICY = (ROOT / "tests/fixtures/scope/policy.json").read_text()
ROUTE = routing.FixtureRoute(routing.DIRECT, None, None, None, "success")


def change(raw=SERVICE_RAW, **fields):
    obj = json.loads(raw)
    obj.update(fields)
    return json.dumps(obj).encode()


def service(**fields):
    obj = json.loads(SERVICE_RAW)
    obj["data"].update(fields)
    return json.dumps(obj).encode()


def dns_data(mutator):
    obj = json.loads(DNS_RAW)
    mutator(obj["data"])
    return json.dumps(obj).encode()


def observe(requests=(DNS, SERVICE), responses=(D, S), **kw):
    opts = dict(project_key=P, mode=obs.MODE, as_of=NOW, budget=8,
                policy_text=POLICY, route_config=DIRECT, routes=(ROUTE,))
    opts.update(kw)
    return obs.observe(requests, responses, **opts)


class AuthorizedObservations(unittest.TestCase):
    def single(self, raw, operation="service"):
        req = obs.Request(APP, operation)
        return observe((req,), (obs.FixtureResponse(APP, operation, raw),))

    def test_golden_authorized_fixture_plan(self):
        result = observe()
        self.assertEqual((result.status, result.reason, result.used, result.remaining),
                         ("complete", "fixture_plan_complete", 2, 6))
        self.assertEqual(len(result.steps[0].dns_records), 2)
        self.assertEqual({r.rrtype for r in result.steps[0].dns_records}, {"A", "AAAA"})
        self.assertEqual(result.steps[1].service,
                         obs.ServiceMetadata(APP, 443, "tcp", "observed", "fixture_web",
                                             "2026-01-02T03:00:00Z", "fixture-service-example"))

    def test_scope_exclusions_and_unlisted_target_never_lookup(self):
        for target in ("fixture-private", "fixture-alias", "fixture-blocked"):
            with self.subTest(target=target), patch.object(obs, "_read", side_effect=AssertionError), \
                    patch.object(routing, "evaluate_fixture", side_effect=AssertionError):
                r = observe((obs.Request(target, "service"),))
                self.assertEqual((r.status, r.reason, r.used), ("blocked", "scope_not_eligible", 0))

    def test_expired_missing_malformed_policy(self):
        for context in ({"policy_text": None}, {"policy_text": "{}"},
                        {"as_of": "2027-01-01T00:00:00Z"}, {"as_of": "2025-01-01T00:00:00Z"}):
            self.assertEqual(observe(**context).reason, "scope_not_eligible")
            self.assertEqual(observe(**context).used, 0)

    def test_scope_rechecked_per_request_and_route(self):
        with patch.object(scope, "evaluate", wraps=scope.evaluate) as fn:
            self.assertEqual(observe().status, "complete")
            self.assertEqual(fn.call_count, 4)

    def test_candidate_dns_data_does_not_authorize_followup(self):
        payload = dns_data(lambda d: d["records"].append({
            "owner": "app.example.test", "rrtype": "CNAME", "value": "alias.example.test",
            "priority": None, "ttl": 3600, "observed_at": "2026-01-02T03:00:00Z"}))
        result = observe((DNS, obs.Request("fixture-alias", "service")),
                         (replace(D, payload=payload), S))
        self.assertEqual((result.status, result.reason, result.used), ("blocked", "scope_not_eligible", 1))
        self.assertEqual(len(result.steps[0].dns_records), 3)
        self.assertFalse(hasattr(result.steps[0], "candidates"))

    def test_unknown_target_and_non_metadata_operations_block(self):
        for request, reason in ((obs.Request("https://example.com", "dns"), "unknown_target"),
                                (obs.Request(APP, "scan"), "unsupported_operation"),
                                (obs.Request("fixture-ipv4", "dns"), "dns_target_not_supported"),
                                (object(), "invalid_request")):
            r = observe((request,))
            self.assertEqual((r.status, r.reason, r.used), ("blocked", reason, 0))

    def test_scope_checked_before_response_payload(self):
        payload = obs.FixtureResponse("fixture-private", "service", b"malformed")
        r = observe((obs.Request("fixture-private", "service"),), (payload,))
        self.assertEqual((r.reason, r.used), ("scope_not_eligible", 0))

    def test_budget_zero_and_exact_exhaustion(self):
        with patch.object(obs, "_read", side_effect=AssertionError):
            self.assertEqual(observe(budget=0), obs.Run("quota_exhausted", "request_budget_exhausted", 0, 0))
        r = observe(budget=1)
        self.assertEqual((r.status, r.used, r.remaining, len(r.steps)), ("quota_exhausted", 1, 0, 1))
        self.assertEqual(observe(budget=2).status, "complete")

    def test_repeated_requests_consumed_individually(self):
        r = observe((SERVICE,) * 9, budget=8)
        self.assertEqual((r.status, r.used, len(r.steps)), ("quota_exhausted", 8, 8))

    def test_route_failure_counts_once_never_reads_response(self):
        with patch.object(obs, "_read", side_effect=AssertionError):
            for context in ({"route_config": None}, {"routes": ()},
                            {"routes": (replace(ROUTE, outcome="timeout"),)},
                            {"route_config": REQUIRED, "routes": (ROUTE,)}):
                r = observe(**context)
                self.assertEqual((r.status, r.reason, r.used, len(r.steps)),
                                 ("blocked", "route_not_eligible", 1, 1))

    def test_required_route_fixture_supported_no_real_proxy(self):
        required = routing.FixtureRoute(routing.REQUIRED, "fixture-route-approved",
                                        "https", "fixture-credential-example", "success")
        self.assertEqual(observe(route_config=REQUIRED, routes=(ROUTE, required)).status, "complete")

    def test_missing_response_stops_and_retains_prior_success(self):
        r = observe(responses=(D,))
        self.assertEqual((r.status, r.reason, r.used), ("failed", "missing_response", 2))
        self.assertEqual(len(r.steps[0].dns_records), 2)

    def test_explicit_mock_failures_no_partial_metadata(self):
        for status in obs.FAILURES:
            r = self.single(change(status=status, data=None))
            self.assertEqual((r.status, r.reason, r.used), ("failed", "fixture_" + status, 1))
            self.assertIsNone(r.steps[0].service)
            self.assertEqual(self.single(change(status=status)).reason, "failure_with_data")

    def test_response_context_and_version(self):
        for fields in ({"version": True}, {"version": 2}, {"project_key": Q},
                       {"mode": "authorized_active"}, {"target_id": "fixture-ipv4"},
                       {"operation": "dns"}, {"status": "unknown"}):
            r = self.single(change(**fields))
            self.assertEqual((r.status, r.used), ("malformed", 1))

    def test_service_endpoint_and_state_metadata_strict(self):
        for fields in ({"port": 80}, {"port": True}, {"transport": "udp"},
                       {"state": "open"}, {"classification": "nginx"},
                       {"state":"not_observed", "classification":"fixture_web"},
                       {"source_ref":"not-a-fixture"}, {"observed_at":"2026-01-02T03:05:01Z"}):
            self.assertEqual(self.single(service(**fields)).status, "malformed")
        r = self.single(service(state="not_observed", classification="unknown"))
        self.assertEqual(r.steps[0].service.state, "not_observed")

    def test_service_payload_banner_headers_and_secret_fields_rejected(self):
        for key in ("banner", "body", "headers", "version", "credential"):
            r = self.single(service(**{key: "RAW_SECRET_MARKER"}))
            self.assertEqual(r.reason, "invalid_fields")
            self.assertNotIn("RAW_SECRET_MARKER", repr(r))

    def test_documentation_ipv4_and_ipv6_services(self):
        for target, port in (("fixture-ipv4", 80), ("fixture-ipv6", 443)):
            payload = change(target_id=target, data=json.loads(service(port=port))["data"])
            r = observe((obs.Request(target, "service"),), (obs.FixtureResponse(target, "service", payload),))
            self.assertEqual((r.status, r.steps[0].service.port), ("complete", port))

    def test_dns_exact_owner_and_no_wildcard(self):
        for owner in ("alias.example.test", "*.example.test"):
            payload = dns_data(lambda d: d["records"][0].update(owner=owner))
            r = self.single(payload, "dns")
            self.assertEqual((r.status, r.reason, r.steps[0].dns_records),
                             ("malformed", "dns_owner_mismatch", ()))

    def test_dns_metadata_stale_and_empty(self):
        r = self.single(dns_data(lambda d: d["records"][0].update(ttl=0)), "dns")
        self.assertIn("stale", {x.freshness for x in r.steps[0].dns_records})
        r = self.single(dns_data(lambda d: d.update(records=[])), "dns")
        self.assertEqual((r.status, r.steps[0].status), ("complete", "empty"))

    def test_dns_inner_project_and_invalid_addresses_rejected_atomically(self):
        for mutator in (lambda d: d.update(project_key=Q),
                        lambda d: d["records"][0].update(value="8.8.8.8")):
            r = self.single(dns_data(mutator), "dns")
            self.assertEqual((r.status, r.reason, r.steps[0].dns_records),
                             ("malformed", "invalid_dns_data", ()))

    def test_malformed_and_oversized_envelopes(self):
        for raw in (b"", b"\xff", b"{}", b"{} trailing", b'{"x":NaN}',
                    b'{"version":1,"version":2}', b"[" * 3000):
            self.assertEqual(self.single(raw).status, "malformed")
        padded = SERVICE_RAW + b" " * (obs.MAX_RESPONSE_BYTES - len(SERVICE_RAW))
        self.assertEqual(self.single(padded).status, "complete")
        self.assertEqual(self.single(padded + b" ").status, "oversized")

    def test_invalid_plan_settings_and_response_table(self):
        for fields in ({"budget":True}, {"budget":9}, {"budget":-1}, {"mode":"authorized_active"},
                       {"project_key":"example.com"}, {"as_of":"now"},
                       {"requests":[DNS]}, {"requests":(DNS,) * 17},
                       {"responses":(D,D)}, {"responses":[S]}, {"responses":(replace(S,payload="raw"),)}):
            r = observe(**fields)
            self.assertEqual((r.status, r.used), ("blocked", 0))

    def test_deterministic_immutable_local_result(self):
        self.assertEqual(observe(), observe(responses=(S,D)))
        with self.assertRaises(FrozenInstanceError):
            observe().status = "changed"
        with self.assertRaises(TypeError):
            obs.TARGETS[APP] = None

    def test_no_network_subprocess_or_retry(self):
        with patch.object(socket, "socket", side_effect=AssertionError), \
                patch.object(socket, "getaddrinfo", side_effect=AssertionError), \
                patch.object(socket, "gethostbyname", side_effect=AssertionError), \
                patch.object(subprocess, "Popen", side_effect=AssertionError):
            self.assertEqual(observe().status, "complete")
            r = observe((SERVICE, DNS), (replace(S, payload=change(status="timeout", data=None)), D))
            self.assertEqual((r.status, r.used, len(r.steps)), ("failed", 1, 1))


if __name__ == "__main__":
    unittest.main()
