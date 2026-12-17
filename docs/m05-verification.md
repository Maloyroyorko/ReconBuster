# M05 — Observation model and schemas verification

**Owner:** Maloy Roy Orko — Web Security Insights  
**Date:** 2026-12-17 (Asia/Dhaka)  
**Gate:** [Issue #5](https://github.com/Maloyroyorko/ReconBuster/issues/5)  
**Status:** Complete; all documented acceptance checks passed.

## Actual acceptance evidence

| Requirement | Verified result |
| --- | --- |
| Versioned, machine-readable schemas | Pass — JSON Schema Draft 2020-12, synthetic v1 and current v2 |
| Strict standard-library validation | Pass — unknown/missing/duplicate fields, invalid types and unsupported versions rejected; bounded size/depth |
| Immutable structured records | Pass — frozen asset, observation, provenance, evidence and record objects; encoder revalidates |
| Stable deterministic IDs and project isolation | Pass — canonical SHA-256 identities, supplied ID verification, cross-project distinction |
| Mandatory provenance, confidence, time and classification | Pass — explicit source/evidence refs, timestamp validation, sensitivity dominance and consistent coverage state |
| Evidence integrity | Pass — bounded in-memory synthetic digest comparison; tampered content rejected |
| Explicit migration | Pass — v1 to v2 derives IDs, preserves all semantics, current v2 validated idempotently; no silent migration |
| Local and hosted tests | Pass — 58/58 local, Ubuntu baseline and pinned-Kali |
| GitHub verification | Pass — 42/42 implementation-tree blob hashes matched; milestone ledger updated |

## Test evidence

[Model specification](observation-model.md), [source](../src/reconbuster/observation.py),
[schemas](../schemas), [synthetic regression fixtures](../tests/fixtures/observations)
and [test suite](../tests/test_observation.py).

Local Python 3.12.16, from the repository root:

```sh
python3 -I -B -m unittest discover -s tests -p 'test_*.py' -v
```

58 tests passed, including the 36 prior tests and 22 new M05 test methods
(with additional positive and negative subcases). The golden v1/v2 fixtures
round-trip exactly; tests confirm deterministic IDs, project/evidence identity
separation, reclassification without ID churn, malformed data rejection,
bounded nesting, missing provenance/labels, invalid time order and coverage,
tampered IDs/digests, explicit migration and redacted error codes. The no-egress
test patches socket creation, DNS and subprocess execution to fail.

Independent supplemental local validation: installed jsonschema 4.26.0's
Draft202012Validator checked both schema documents against the meta-schema
and validated their corresponding fixtures; each schema rejected three
structurally invalid mutations (missing provenance, missing sensitivity,
unknown raw observation field). No new dependency is used in the project,
manifest or CI. Runtime checks also enforce semantic invariants not
expressed by the structural JSON Schema.

## GitHub CI evidence

- [Implementation commit ca9b246](https://github.com/Maloyroyorko/ReconBuster/commit/ca9b246eff2827624fe1f5f6020695bafc2fc328):
  all 42 files on main matched the local tested tree by Git blob hash.
- [Hosted baseline run 50031739931](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50031739931),
  [job 154231008711](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50031739931/job/154231008711):
  completed successfully; logs report 58 tests in 0.028 seconds, OK.
- [Pinned Kali run 50031739910](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50031739910),
  [job 154231008314](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50031739910/job/154231008314):
  completed successfully; Kali 2026.4 reported 58 tests in 0.039 seconds, OK.
  Full package inventory SHA-256 exactly matched M03:
  `f461c72a33e9c1df9a1917192ddf5f23722703bb070aa90df81a9ac7da437fb4`.
  Image digest, package lock and CI workflow are unchanged.

## Decisions and limitations

V1 is a deliberately supplied synthetic legacy/input contract, not a released
historical storage format. V2 is the current canonical data record. The
schemas accept only opaque synthetic fixture references and limited enums,
not actual URLs, raw artifact contents, secrets, real personal or target data.
Sensitivity is supplied metadata with validated hierarchy, not automatic
secret detection or confidentiality enforcement. Evidence validation verifies
a declared digest, not authenticity. No actual collection, real authorization,
storage, resumable workflow or adapter integration was performed.

M06 remains planned, awaiting explicit owner instruction.
