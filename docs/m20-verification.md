# M20 verification — Correlation, asset graph and coverage

**Owner:** Maloy Roy Orko — Web Security Insights  
**Date:** 2026-12-18  
**Issue:** [#20](https://github.com/Maloyroyorko/ReconBuster/issues/20)  
**Implementation:** [407445208eb9a6b07f5779c0f4697f401d98a085](https://github.com/Maloyroyorko/ReconBuster/commit/407445208eb9a6b07f5779c0f4697f401d98a085)  
**Tree:** `02a23d51172253a4dd4f56ff8534a2853f0a223e`

## Acceptance checks

| Criterion | Result |
| --- | --- |
| Bounded versioned fixed fictional nodes, relationships and expected checks | Pass |
| Deterministic project-bound identities and distinct evidence links; duplicate counts | Pass |
| Explicit coverage for all six expected checks, including absent and conflicting evidence | Pass |
| Reject unapproved material, missing endpoints and missing check assets atomically | Pass |
| No authorization inference, relationship discovery, scheduling, network or dispatch | Pass |
| Seven changed GitHub implementation blobs verified against local hashes | Pass |
| Local regression and both hosted CI workflows | Pass |

## Verification evidence

| Environment | Result | Evidence |
| --- | --- |
| Local isolated Python regression | 417/417, 28 new | `python3 -I -B -m unittest discover -s tests -p 'test_*.py' -q` |
| Hosted repository baseline | 417/417 in 0.822s, 28 new | [Run 50286743925](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50286743925), job 155106478573 |
| Pinned Kali fixture | 417/417 in 0.538s, 28 new | [Run 50286743908](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50286743908), job 155106478576 |

Both hosted job logs showed all 28 new tests and successful regression
summaries. Kali inventory matches M03:
`f461c72a33e9c1df9a1917192ddf5f23722703bb070aa90df81a9ac7da437fb4`.

The [contract](correlation-inventory.md) specifies four fixed fictional
nodes, three pre-authored relationships and six expected check labels.
Fourteen rows yield four nodes, three edges, six coverage records,
thirteen distinct evidence records and one duplicate. No general asset
correlation, previous-module data ingestion, network or M21 work is present.
