"""M04 synthetic cases; no live network, credentials, or targets."""

from dataclasses import asdict
import copy
import importlib.util
import json
from pathlib import Path
import socket
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "reconbuster_scope_test", ROOT / "src/reconbuster/scope.py")
SCOPE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = SCOPE
SPEC.loader.exec_module(SCOPE)
FIXTURES = ROOT / "tests/fixtures/scope"
POLICY = (FIXTURES / "policy.json").read_text(encoding="utf-8")
CASES = json.loads((FIXTURES / "cases.json").read_text(encoding="utf-8"))
AS_OF = "2026-12-17T00:00:00Z"
BASE = {"target": "https://app.example.test/public", "method": "GET",
        "mode": "offline_fixture", "as_of": AS_OF}


def evaluate(policy=POLICY, **fields):
    return SCOPE.evaluate(policy, **(BASE | fields))


def altered(mutator):
    data = json.loads(POLICY)
    mutator(data)
    return json.dumps(data)


class ScopePolicy(unittest.TestCase):
    def test_fixture_gate_before_mock_dispatch(self):
        # The mock is a sentinel, not a real transport. No network execution API
        # exists in M04. Denied/review results must never reach the sentinel.
        counts = {"eligible": 0, "deny": 0, "review": 0}
        with patch.object(socket, "socket", side_effect=AssertionError("network forbidden")), \
             patch.object(socket, "getaddrinfo", side_effect=AssertionError("DNS forbidden")), \
             patch.object(subprocess, "run", side_effect=AssertionError("subprocess forbidden")):
            for case in CASES:
                with self.subTest(case=case["id"]):
                    mock_dispatch = Mock()
                    result = evaluate(target=case["target"], method=case["method"])
                    if result.fixture_eligible:
                        mock_dispatch(case["id"])
                    self.assertEqual((result.status, result.reason),
                                     (case["status"], case["reason"]))
                    if case["status"] == "eligible":
                        mock_dispatch.assert_called_once_with(case["id"])
                    else:
                        mock_dispatch.assert_not_called()
                    counts[result.status] += 1
        self.assertEqual(counts, {"eligible": 9, "deny": 18, "review": 21})

    def test_missing_policy(self):
        self.assertEqual(evaluate(None), SCOPE.Decision("deny", "missing_policy"))

    def test_other_modes_denied(self):
        for mode in ("passive", "active", "live", "", None, True, {}, "offline"):
            with self.subTest(mode=mode):
                result = evaluate(mode=mode)
                self.assertEqual(result.reason, "mode_not_supported")
                self.assertFalse(result.fixture_eligible)

    def test_policy_window_boundary(self):
        for stamp, reason in (
            ("2025-12-31T23:59:59Z", "policy_not_yet_valid"),
            ("2026-01-01T00:00:00Z", "fixture_scope_match"),
            ("2026-12-31T23:59:59Z", "fixture_scope_match"),
            ("2027-01-01T00:00:00Z", "policy_expired"),
        ):
            with self.subTest(stamp=stamp):
                self.assertEqual(evaluate(as_of=stamp).reason, reason)

    def test_ambiguous_evaluation_time(self):
        for stamp in (None, 1, "2026-12-17", "2026-12-17T00:00:00+00:00",
                      "2026-02-30T00:00:00Z", "2026-12-17T00:00:60Z"):
            with self.subTest(stamp=stamp):
                result = evaluate(as_of=stamp)
                self.assertEqual((result.status, result.reason),
                                 ("review", "ambiguous_evaluation_time"))
                self.assertFalse(result.fixture_eligible)

    def test_unknown_or_wrong_version(self):
        for version in (0, 2, True, "1", None):
            with self.subTest(version=version):
                self.assertEqual(evaluate(altered(lambda p: p.update(version=version))).reason,
                                 "invalid_policy")

    def test_unknown_fields_and_missing_fields(self):
        invalid = [
            altered(lambda p: p.update(extra=True)),
            altered(lambda p: p.pop("authority_ref")),
            altered(lambda p: p["allow"][0].update(extra=True)),
            altered(lambda p: p["exclude"][0].update(methods=["GET"])),
            altered(lambda p: p["allow"][0]["host"].update(extra=True)),
        ]
        for policy in invalid:
            with self.subTest(policy=invalid.index(policy)):
                self.assertEqual(evaluate(policy).reason, "invalid_policy")

    def test_malformed_policy_json_and_duplicates(self):
        cases = ("", "{", "[]", "null", 1, b"{}", " " * (SCOPE.MAX_POLICY + 1),
                 '[' * 2000 + ']' * 2000,
                 POLICY.replace('"version": 1,', '"version": 1, "version": 1,'),
                 POLICY.replace('"kind": "dns_exact",', '"kind": "dns_exact", "kind": "dns_exact",', 1))
        for index, policy in enumerate(cases):
            with self.subTest(index=index):
                result = evaluate(policy)
                self.assertEqual((result.status, result.reason), ("deny", "invalid_policy"))

    def test_invalid_policy_identifiers_and_dates(self):
        for mutator in (
            lambda p: p.update(policy_id="space id"),
            lambda p: p.update(authority_ref=""),
            lambda p: p.update(authority_ref={"text": "sample"}),
            lambda p: p.update(valid_from="2027-01-01T00:00:00Z"),
            lambda p: p.update(valid_until="not-a-date"),
            lambda p: p.update(mode="live"),
            lambda p: p["allow"][0].update(id=p["exclude"][0]["id"]),
        ):
            self.assertEqual(evaluate(altered(mutator)).reason, "invalid_policy")

    def test_invalid_allow_constraints(self):
        for key, values in {
            "ports": ([], [0], [65536], [True], ["443"], [443, 443], {}),
            "methods": ([], ["POST"], ["get"], ["GET", "GET"], [None]),
            "scheme": ("ftp", None, ["https"]),
            "paths": ([], ["/public/"], ["/a/../b"], ["/a//b"], ["/%20"],
                      ["/public", "/public"], ["relative"], [None]),
        }.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    self.assertEqual(evaluate(altered(
                        lambda p: p["allow"][0].update({key: value}))).reason, "invalid_policy")

    def test_invalid_host_rules(self):
        for kind, raw in (
            ("dns_exact", "*.example.test"), ("dns_exact", "test"),
            ("dns_exact", "app.example.test."), ("dns_exact", "192.0.2.1"),
            ("dns_descendants", "xn--sample.example.test"),
            ("dns_exact", "bad_label.example.test"), ("dns_exact", "éxample.test"),
            ("ip_exact", "192.0.2.001"), ("ip_exact", "::ffff:192.0.2.1"),
            ("ip_network", "192.0.2.1/24"), ("ip_network", "192.0.2.0/255.255.255.0"),
            ("ip_network", "0.0.0.0/0"), ("ip_network", "::/0"),
            ("ip_network", "::ffff:0:0/96"), ("unknown", "sample.test"),
        ):
            with self.subTest(kind=kind, raw=raw):
                result = evaluate(altered(lambda p: p["allow"][0].update(
                    host={"kind": kind, "value": raw})))
                self.assertEqual(result.reason, "invalid_policy")

    def test_empty_allow_defaults_to_deny(self):
        result = evaluate(altered(lambda p: p.update(allow=[])))
        self.assertEqual((result.status, result.reason), ("deny", "no_matching_allow"))

    def test_exclusion_overrides_explicit_allow(self):
        def add(p):
            conflict = copy.deepcopy(p["allow"][0])
            conflict["id"] = "conflicting-allow"
            conflict["paths"] = ["/public/private"]
            p["allow"].insert(0, conflict)
        result = evaluate(altered(add), target="https://app.example.test/public/private")
        self.assertEqual(result.reason, "explicit_exclusion")
        self.assertEqual(result.rule_ids, ("private-path",))

    def test_ip_network_version_separation_and_ipv4_cidr(self):
        policy = altered(lambda p: p["allow"][2].update(
            host={"kind": "ip_network", "value": "192.0.2.0/28"}))
        self.assertTrue(evaluate(policy, target="http://192.0.2.14/", method="HEAD").fixture_eligible)
        self.assertEqual(evaluate(policy, target="http://192.0.2.16/", method="HEAD").reason,
                         "no_matching_allow")
        self.assertEqual(evaluate(policy, target="http://[2001:db8:1::1]/", method="HEAD").reason,
                         "no_matching_allow")

    def test_no_automatic_authorization_of_candidate(self):
        for target in ("https://new.example.test/", "https://192.0.2.10/",
                       "https://new.app.example.test/public"):
            self.assertFalse(evaluate(target=target).fixture_eligible)

    def test_determinism_and_policy_fingerprint(self):
        first = evaluate()
        self.assertEqual(first, evaluate())
        self.assertEqual(first, evaluate(json.dumps(json.loads(POLICY), sort_keys=True)))
        self.assertEqual(first.policy_id, "synthetic-scope-v1")
        self.assertEqual(first.policy_version, 1)
        self.assertRegex(first.policy_digest, r"^[0-9a-f]{64}$")
        self.assertEqual(first.rule_ids, ("exact-web",))
        changed = evaluate(altered(lambda p: p.update(authority_ref="changed-fixture-ref")))
        self.assertNotEqual(first.policy_digest, changed.policy_digest)

    def test_rule_order_does_not_change_outcome(self):
        def add_and_reverse(p):
            conflict = copy.deepcopy(p["allow"][0])
            conflict["id"] = "additional-match"
            p["allow"].append(conflict)
            p["allow"].reverse()
        result = evaluate(altered(add_and_reverse))
        self.assertEqual(result.reason, "fixture_scope_match")
        self.assertEqual(result.rule_ids, ("additional-match", "exact-web"))

    def test_redacted_decisions(self):
        result = evaluate(target="https://app.example.test/public?sample=not-for-output")
        serialized = json.dumps(asdict(result))
        for forbidden in ("https://", "app.example.test", "sample", "not-for-output",
                          "synthetic-authorization-only"):
            self.assertNotIn(forbidden, serialized)
        self.assertFalse(result.fixture_eligible)

    def test_target_types_and_length_fail_closed(self):
        for target in (None, 4, {"host": "example.test"}, "a" * (SCOPE.MAX_TARGET + 1)):
            with self.subTest(target_type=type(target).__name__):
                result = evaluate(target=target)
                self.assertEqual(result.reason, "ambiguous_target")
                self.assertFalse(result.fixture_eligible)

    def test_rule_list_limits(self):
        policy = altered(lambda p: p.update(allow=[p["allow"][0]] * (SCOPE.MAX_RULES + 1)))
        self.assertEqual(evaluate(policy).reason, "invalid_policy")
