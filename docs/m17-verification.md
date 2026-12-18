# M17 verification — Exposure and repository metadata

**Owner:** Maloy Roy Orko — Web Security Insights  
**Date:** 2026-12-18  
**Issue:** [#17](https://github.com/Maloyroyorko/ReconBuster/issues/17)  
**Implementation:** [479fe47903190d8a2dc7d059fdeea554e944df3f](https://github.com/Maloyroyorko/ReconBuster/commit/479fe47903190d8a2dc7d059fdeea554e944df3f)  
**Tree:** `58ae6c34f9f93d30f36f026658711228c12ef631`

## Acceptance checks

| Criterion | Result |
| --- | --- |
| Bounded versioned fixed fictional repository and artifact metadata | Pass |
| Pre-labeled synthetic indicator vs no indicator supplied; no verified finding | Pass |
| No raw marker values or marker hashes in exports | Pass |
| Stable project-bound record identities, evidence provenance, deduplication | Pass |
| Atomic rejection of unapproved inputs; no live scanning, credential validation or execution | Pass |
| Seven changed GitHub implementation blobs verified against local hashes | Pass |
| Local regression and both hosted CI workflows | Pass |

## Verification evidence

| Environment | Result | Evidence |
| --- | --- | --- |
| Local isolated Python regression | 335/335, 26 new | `python3 -I -B -m unittest discover -s tests -p 'test_*.py' -q` |
| Hosted repository baseline | 335/335 in 0.763s, 26 new | [Run 50260309665](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50260309665), job 155017053491 |
| Pinned Kali fixture | 335/335 in 0.363s, 26 new | [Run 50260309591](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50260309591), job 155017052697 |

Both hosted job logs showed all 26 new tests and successful regression
summaries. Kali inventory matches M03:
`f461c72a33e9c1df9a1917192ddf5f23722703bb070aa90df81a9ac7da437fb4`.

The [contract](exposure-inventory.md) limits inputs to three fixed,
pre-labeled fictional specimens. Five supplied rows yield three
records, four evidence records and one duplicate. Markers are
plain synthetic non-credentials and excluded from exported records
and hashes. No actual secret detection, repository collection,
credential validation, network calls or M18 work is present.
