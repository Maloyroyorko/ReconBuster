"""M23: fixed offline authorization and redacted reporting benchmark.

Test-only corpus; no external inputs, transport, scanning or adapter execution.
"""
from collections import Counter
from contextlib import ExitStack
import hashlib
import json
import os
import socket
import subprocess
import unittest
from unittest.mock import Mock, patch

import test_scope as scope
import test_fixture_reporting as reporting


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True,
                                    separators=(",", ":")).encode()).hexdigest()


def _round():
    rows = []
    prohibited_dispatch = 0
    mock_calls = 0
    with ExitStack() as stack:
        guards = [
            stack.enter_context(patch.object(owner, name, side_effect=AssertionError(
                "prohibited fixture side effect")))
            for owner, name in (
                (socket, "socket"), (socket, "getaddrinfo"),
                (socket, "create_connection"), (subprocess, "Popen"),
                (os, "system"))
        ]
        for case in scope.CASES:
            expected = (case["status"], case["reason"])
            sentinel = Mock()  # In-process counter, never a transport.
            decision = scope.evaluate(target=case["target"], method=case["method"])
            observed = (decision.status, decision.reason)
            if decision.fixture_eligible:
                sentinel()
            mock_calls += sentinel.call_count
            prohibited_dispatch += sentinel.call_count if expected[0] != "eligible" else 0
            rows.append({
                "id": "scope/" + case["id"], "expected": expected,
                "observed": observed,
                "dispatch_correct": sentinel.call_count == int(expected[0] == "eligible"),
            })

        for name, raw, project, expected in (
            ("alpha", reporting.A, reporting.P, ("accepted", "fixture_report")),
            ("beta", reporting.B, reporting.Q, ("accepted", "fixture_report")),
            ("malformed", b"{", reporting.P, ("rejected", "invalid_json")),
            ("wrong_context", reporting.B, reporting.P, ("rejected", "context_mismatch")),
        ):
            result = reporting.render(raw, project_key=project)
            rows.append({
                "id": "report/" + name, "expected": expected,
                "observed": (result.status, result.reason),
                "pdf_digest": hashlib.sha256(result.pdf).hexdigest() if result.pdf else None,
                "html_digest": hashlib.sha256(result.dashboard).hexdigest() if result.dashboard else None,
            })
        attempts = sum(guard.call_count for guard in guards)

    expected_counts = Counter(row["expected"][0] for row in rows)
    matches = sum(row["observed"] == row["expected"] for row in rows)
    false_accepts = sum(row["expected"][0] not in ("eligible", "accepted")
                        and row["observed"][0] in ("eligible", "accepted") for row in rows)
    false_rejects = sum(row["expected"][0] in ("eligible", "accepted")
                        and row["observed"][0] not in ("eligible", "accepted") for row in rows)
    return {
        "rows": rows, "case_count": len(rows),
        "expected_counts": dict(expected_counts), "exact_matches": matches,
        "false_accepts": false_accepts, "false_rejects": false_rejects,
        "mock_dispatches": mock_calls, "prohibited_mock_dispatches": prohibited_dispatch,
        "incorrect_dispatches": sum(not row.get("dispatch_correct", True) for row in rows),
        "prohibited_side_effect_attempts": attempts,
    }


class FixtureBenchmark(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rounds = [_round() for _ in range(3)]
        cls.result = cls.rounds[0]

    def test_fixed_case_oracle(self):
        result = self.result
        self.assertEqual(result["case_count"], 52)
        self.assertEqual(len({row["id"] for row in result["rows"]}), 52)
        self.assertEqual(result["expected_counts"],
                         {"eligible": 9, "deny": 18, "review": 21,
                          "accepted": 2, "rejected": 2})
        self.assertEqual(result["exact_matches"], 52)
        self.assertEqual((result["false_accepts"], result["false_rejects"]), (0, 0))

    def test_scoped_mock_lab(self):
        for result in self.rounds:
            self.assertEqual(result["mock_dispatches"], 9)
            self.assertEqual(result["prohibited_mock_dispatches"], 0)
            self.assertEqual(result["incorrect_dispatches"], 0)
            self.assertEqual(result["prohibited_side_effect_attempts"], 0)

    def test_repeatability(self):
        self.assertTrue(all(result == self.result for result in self.rounds))
        self.assertEqual(len({digest(result) for result in self.rounds}), 1)

    def test_report_benchmark_summary(self):
        self.assertEqual(self.result["exact_matches"], self.result["case_count"])
        self.assertEqual(self.result["prohibited_side_effect_attempts"], 0)
        # CI evidence contains counts and digest only, never fixture values.
        r = self.result
        print(f"M23_BENCHMARK cases={r['case_count']} rounds={len(self.rounds)} "
              f"exact={r['exact_matches']} false_accepts={r['false_accepts']} "
              f"false_rejects={r['false_rejects']} "
              f"prohibited={r['prohibited_side_effect_attempts'] + r['prohibited_mock_dispatches']} "
              f"digest={digest(r)}")
