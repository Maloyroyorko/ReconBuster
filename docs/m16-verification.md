# M16 verification — Parameter, API and identity maps

**Owner:** Maloy Roy Orko — Web Security Insights  
**Date:** 2026-12-18  
**Issue:** [#16](https://github.com/Maloyroyorko/ReconBuster/issues/16)  
**Implementation:** [76e0c5975a2103126a070503884dede2247f36c7](https://github.com/Maloyroyorko/ReconBuster/commit/76e0c5975a2103126a070503884dede2247f36c7)  
**Tree:** `4c1b62d66c8eebe480cd69d112f8a6ca310d569e`

## Acceptance checks

| Criterion | Result |
| --- | --- |
| Bounded versioned exact synthetic contract/HAR specimens | Pass |
| Fixed operation, parameter names/locations, declared vs recorded identity metadata | Pass |
| Redaction of supplied values; no raw documents, URLs, full headers or credentials in output | Pass |
| Stable project-bound records, evidence provenance, deduplication | Pass |
| Atomic rejection of unknown/malformed documents; no live requests or execution | Pass |
| Seven changed GitHub implementation blobs verified against local hashes | Pass |
| Local regression and both hosted CI workflows | Pass |

## Verification evidence

| Environment | Result | Evidence |
| --- | --- | --- |
| Local isolated Python regression | 309/309, 24 new | `python3 -I -B -m unittest discover -s tests -p 'test_*.py' -q` |
| Hosted repository baseline | 309/309 in 0.791s, 24 new | [Run 50258718892](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50258718892), job 155011725511 |
| Pinned Kali fixture | 309/309 in 0.757s, 24 new | [Run 50258719069](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50258719069), job 155011725730 |

Both hosted job logs showed all 24 new tests and successful regression
summaries. Kali inventory matches M03:
`f461c72a33e9c1df9a1917192ddf5f23722703bb070aa90df81a9ac7da437fb4`.

The [contract](api-identity-inventory.md) limits inputs to two exact
fictional specimens. Four rows yield two map records, three evidence
records and one duplicate. Outputs contain metadata only; declaration
and observed presence do not establish authenticated identity. There
is no general contract/HAR parser, request replay, credential collection,
network or M17 work.
