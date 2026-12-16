# M04 — Authorization and scope engine verification

**Owner:** Maloy Roy Orko — Web Security Insights  
**Date:** 2026-12-17 (Asia/Dhaka)  
**Gate:** [Issue #4](https://github.com/Maloyroyorko/ReconBuster/issues/4)  
**Status:** Blocked on pinned-Kali CI; implementation and baseline verification passed.

## Actual acceptance evidence

| Requirement | Result |
| --- | --- |
| Versioned strict policy, validity interval and authorization reference | Pass |
| Exact and descendant DNS, explicit IPv4/IPv6/CIDR host rules | Pass |
| Explicit scheme/port/GET or HEAD/path rules and exclusion precedence | Pass |
| Missing/invalid/expired/unsupported inputs default deny; ambiguous inputs are review and blocked | Pass |
| Stable redacted reason codes and policy digest | Pass |
| Negative synthetic fixtures prevented from reaching mock dispatch | Pass |
| Local standard-library test suite | Pass — 36/36 |
| Hosted Ubuntu baseline test suite | Pass — 36/36 |
| Pinned-Kali fixture test suite | Blocked — Docker Hub registry authentication and rate limit before tests |
| GitHub implementation file verification and status ledger | Pass — 33/33 implementation-tree hashes matched; ledger records blocked gate |

## Test results and reproducibility

The [scope specification](scope-policy.md), [evaluator](../src/reconbuster/scope.py),
[synthetic policy](../tests/fixtures/scope/policy.json) and
[case matrix](../tests/fixtures/scope/cases.json) define the offline-only component.

Local Python 3.12.16 (Debian), from the repository root:

```sh
python3 -I -B -m unittest discover -s tests -p 'test_*.py' -v
```

36 tests ran; exit 0. This includes 16 prior baseline/environment tests and 20
scope test methods, one of which checks all 48 synthetic target cases:

| Case outcome | Count | Fixture mock dispatch |
| --- | ---: | --- |
| Eligible | 9 | Exactly once per eligible case |
| Deny | 18 | None |
| Review | 21 | None |
| Total | 48 | 39 blocked |

The mock-dispatch test patches socket creation, DNS and subprocess execution
to fail. No network requests or reconnaissance tools were invoked by these
tests. It does not prove enforcement by a real transport; no such transport
is implemented.

## GitHub CI evidence

- [Implementation commit 32156e5](https://github.com/Maloyroyorko/ReconBuster/commit/32156e5c66c3e2f9b361caf1a25f1186ed984436):
  main pointed to this commit; all 33 published file Git blob hashes matched
  the local tested tree.
- [Repository baseline run 49904035125](https://github.com/Maloyroyorko/ReconBuster/actions/runs/49904035125),
  [job 153798751149](https://github.com/Maloyroyorko/ReconBuster/actions/runs/49904035125/job/153798751149):
  completed successfully; decoded logs show 36/36 tests passing.
- [Kali development fixture run 49904035439](https://github.com/Maloyroyorko/ReconBuster/actions/runs/49904035439):
  initial [job 153798751408](https://github.com/Maloyroyorko/ReconBuster/actions/runs/49904035439/job/153798751408)
  failed fetching the unchanged pinned Kali image metadata (registry token HTTP
  401). One retry, [job 153799156426](https://github.com/Maloyroyorko/ReconBuster/actions/runs/49904035439/job/153799156426),
  failed in the same build stage with HTTP 429 (too many failed login attempts).
  No M04 tests ran inside Kali on either attempt.

The registry was not retried further. The existing M03 digest and package lock
remain unchanged. The status-only verification/ledger commit skips CI to
avoid automatically triggering another attempt against the rate-limited
registry; no implementation or workflow changes are included in that commit.
This is not a substitute for a successful Kali run.

## Remaining gate

Once registry access is healthy, re-run the failed pinned-Kali workflow using
the same implementation commit, verify its complete package-version inventory
and actual scope-test results, then record the evidence and close M04. Do not
weaken locks, change trust boundaries, or bypass registry access limits to
obtain a passing status.

No live scope authorization, real target traffic, transport, network policy,
proxy configuration or observation schemas are included. M05 remains planned.
