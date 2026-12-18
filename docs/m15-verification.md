# M15 verification — JavaScript and artifact inventory

**Owner:** Maloy Roy Orko — Web Security Insights  
**Date:** 2026-12-18  
**Issue:** [#15](https://github.com/Maloyroyorko/ReconBuster/issues/15)  
**Implementation:** [191ad8a462e6c887e480ada4845b43b3bd7a2b7b](https://github.com/Maloyroyorko/ReconBuster/commit/191ad8a462e6c887e480ada4845b43b3bd7a2b7b)  
**Tree:** `f9acb706a7147986189edff8b39f51c6acbc46a3`

## Acceptance checks

| Criterion | Result |
| --- | --- |
| Versioned bounded fixed offline fixture parsing | Pass |
| Exact SHA-256 hashes, sizes, line counts and synthetic comment labels | Pass |
| Approved fictional source references, timestamp and project provenance | Pass |
| Deterministic record and evidence IDs and duplicate accounting | Pass |
| Atomic rejection of unknown or malformed inputs; no execution or retrieval | Pass |
| Seven changed GitHub implementation blobs verified against local hashes | Pass |
| Local regression and both hosted CI workflows | Pass |

## Verification evidence

| Environment | Result | Evidence |
| --- | --- | --- |
| Local isolated Python regression | 285/285, 23 new | `python3 -I -B -m unittest discover -s tests -p 'test_*.py' -q` |
| Hosted repository baseline | 285/285 in 0.497s, 23 new | [Run 50255766266](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50255766266), job 155001802058 |
| Pinned Kali fixture | 285/285 in 0.624s, 23 new | [Run 50255766231](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50255766231), job 155001801650 |

Both hosted job logs showed all 23 new tests and successful regression
summaries. Kali inventory matches M03:
`f461c72a33e9c1df9a1917192ddf5f23722703bb070aa90df81a9ac7da437fb4`.

The [artifact contract](artifact-inventory.md) limits inputs to three
exact fictional specimens. Six supplied rows yield three artifacts and
five evidence records with one duplicate. Annotation recognition is
specific to these specimens, not a general JavaScript parser. No script
execution, arbitrary artifact ingestion, file retrieval, secret scanning,
network, or M16 work is present.
