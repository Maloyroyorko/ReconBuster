# M04 — Authorization and scope engine verification

**Owner:** Maloy Roy Orko — Web Security Insights  
**Date:** 2026-12-17 (Asia/Dhaka)  
**Gate:** [Issue #4](https://github.com/Maloyroyorko/ReconBuster/issues/4)  
**Status:** Complete; all acceptance checks passed, including pinned-Kali CI after registry recovery.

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
| Pinned-Kali fixture test suite | Pass — 36/36; package inventory matches M03 lock |
| GitHub implementation file verification and status ledger | Pass — 33/33 implementation-tree and 34/34 blocked-status tree hashes matched; ledger records completed gate |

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

At the time the blockage was recorded, retries were stopped. The existing M03
digest and package lock remained unchanged. [Blocked-status commit 8e3dc9f](https://github.com/Maloyroyorko/ReconBuster/commit/8e3dc9fe11dc341290068df967fde3bd4c696c7c)
skipped CI to avoid another automatic rate-limited registry attempt. All 34
file hashes at that commit matched the local tested tree; compared with the
implementation commit, only README, milestone ledger, and M04 verification
documentation differed. Local test rerun on resumption passed 36/36.

## Resumption and successful pinned-Kali verification

On 2026-12-17 (Asia/Dhaka), the owner explicitly resumed M04 verification.
Docker's public service status reported operational. The existing Kali workflow
was retried once on the unchanged implementation commit.

- [Successful retry, job 154221556579](https://github.com/Maloyroyorko/ReconBuster/actions/runs/49904035439/job/154221556579):
  workflow completed successfully. Logs verify the exact checkout commit
  `32156e5c66c3e2f9b361caf1a25f1186ed984436`.
- Kali 2026.4, Python 3.14.10, SQLite 3.54.1, dpkg 1.23.12+kali1, and the
  unchanged base-image digest `sha256:b09160bee24f9245b079960ea699e5160177c76b3032d90db1180c4820aa7e40`.
- Complete package inventory SHA-256:
  `f461c72a33e9c1df9a1917192ddf5f23722703bb070aa90df81a9ac7da437fb4`.
  This exactly equals the expected M03 manifest hash; the build wrapper
  fails if it differs.
- The network-disabled fixture ran all 36 tests in 0.043 seconds, result OK.
  In particular the mock dispatch boundary and deterministic policy
  fingerprint tests passed. No live transport was invoked.
- The hosted repository baseline job remains successful. No registry access
  limits were bypassed and no image, dependency, scope, test or workflow change
  was made. The existing checkout action deprecation warning remains a
  non-blocking maintenance consideration.

All M04 acceptance criteria are satisfied. Mark the milestone complete and
retain evidence of the earlier external registry failures.

No live scope authorization, real target traffic, transport, network policy,
proxy configuration or observation schemas are included. M05 remains planned.
