# M21 verification — Per-application exports and evidence vault

**Owner:** Maloy Roy Orko — Web Security Insights  
**Date:** 2026-12-18  
**Issue:** [#21](https://github.com/Maloyroyorko/ReconBuster/issues/21)  
**Implementation:** [f0e64be080112bded5e3db5be4d618e4dd9df6c8](https://github.com/Maloyroyorko/ReconBuster/commit/f0e64be080112bded5e3db5be4d618e4dd9df6c8)  
**Tree:** `b57e8c78740e270a16d486a8692094dbe3b6a77d`

## Acceptance checks

| Criterion | Result |
| --- | --- |
| Bounded versioned fixed fictional input for exactly two project keys | Pass |
| Canonical redacted JSON, unique project-bound records and evidence links | Pass |
| Semantic checksum reproducibility across reorder and duplicate replay | Pass |
| Private local project separation, non-overwriting publication and rejection of unsafe files | Pass |
| Rejection of cross-project and unapproved input; no raw markers in exports or hashes | Pass |
| Eight changed implementation blobs verified against local hashes | Pass |
| Local regression and both hosted workflows | Pass |

## Verification evidence

| Environment | Result | Evidence |
| --- | --- | --- |
| Local isolated Python regression | 445/445, 28 new | `python3 -I -B -m unittest discover -s tests -p 'test_*.py' -q` |
| Hosted repository baseline | 445/445 in 0.853s, 28 new | [Run 50293346106](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50293346106), job 155128769574 |
| Pinned Kali fixture | 445/445 in 0.390s, 28 new | [Run 50293346040](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50293346040), job 155128769270 |

Both hosted job logs showed all 28 new tests and successful regression
summaries. Kali inventory matches M03:
`f461c72a33e9c1df9a1917192ddf5f23722703bb070aa90df81a9ac7da437fb4`.

## Local golden bundle semantic SHA-256

- alpha: `9e586d3835f849b114fc88ec8d099329cb1c7bcd062c08ab9fcc94d9c5a98870` (1571 bundle bytes)
- beta: `dbc91f46f9f823722255c1cce5bc635e357203339c903ffafc1986c30c095f48` (1565 bundle bytes)

Each fixture has four rows, two unique records, three distinct evidence
records and one duplicate. The [contract](fixture-vault.md) documents
the fixed catalog and local filesystem trust assumptions. This is a
private unencrypted fixture-only workspace; no production vault,
arbitrary exports, prior-module integration or M22 work.
