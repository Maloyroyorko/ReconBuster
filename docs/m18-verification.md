# M18 verification — Cloud, contacts and advisory maps

**Owner:** Maloy Roy Orko — Web Security Insights  
**Date:** 2026-12-18  
**Issue:** [#18](https://github.com/Maloyroyorko/ReconBuster/issues/18)  
**Implementation:** [365a4870cae47d3c68698fb3ea582544c9a89e27](https://github.com/Maloyroyorko/ReconBuster/commit/365a4870cae47d3c68698fb3ea582544c9a89e27)  
**Tree:** `bbb10699b04c12fd0d93f033acc345c297e5cb48`

## Acceptance checks

| Criterion | Result |
| --- | --- |
| Bounded versioned fixed fictional cloud, role-contact and advisory records | Pass |
| Distinct source kinds and exact approved metadata, context only | Pass |
| No personal contacts, credential fields, actual resources or real advisory IDs accepted | Pass |
| Stable project-bound record identity, evidence provenance, duplicate counts | Pass |
| Atomic rejection; no calls, mutations, messages, vulnerability or authority claims | Pass |
| Seven changed GitHub implementation blobs verified against local hashes | Pass |
| Local regression and both hosted CI workflows | Pass |

## Verification evidence

| Environment | Result | Evidence |
| --- | --- | --- |
| Local isolated Python regression | 362/362, 27 new | `python3 -I -B -m unittest discover -s tests -p 'test_*.py' -q` |
| Hosted repository baseline | 362/362 in 0.526s, 27 new | [Run 50261778597](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50261778597), job 155021995043 |
| Pinned Kali fixture | 362/362 in 0.505s, 27 new | [Run 50261778771](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50261778771), job 155021995419 |

Both hosted job logs showed all 27 new tests and successful regression
summaries. Kali inventory matches M03:
`f461c72a33e9c1df9a1917192ddf5f23722703bb070aa90df81a9ac7da437fb4`.

The [contract](cloud-context-inventory.md) restricts inputs to six
fixed fictional records. Eight supplied rows yield six context records,
seven unique evidence records and one duplicate. There is no general
cloud export parser, live resource access, personal contact collection,
actual advisory lookup or applicability matching, messaging, resource
mutation or M19 work.
