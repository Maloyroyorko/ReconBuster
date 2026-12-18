# M13 verification — Historical URL and archive inventory

**Owner:** Maloy Roy Orko — Web Security Insights  
**Date:** 2026-12-18  
**Issue:** [#13](https://github.com/Maloyroyorko/ReconBuster/issues/13)  
**Implementation:** [2a343c1f26d1f074bb8fbbc42bd9562a2c77644b](https://github.com/Maloyroyorko/ReconBuster/commit/2a343c1f26d1f074bb8fbbc42bd9562a2c77644b)  
**Tree:** `07fbfbfd05aa611c3216fbc361a84562064f718e`

## Acceptance checks

| Criterion | Result |
| --- | --- |
| Bounded versioned local archive fixture import with explicit source, project and timestamp | Pass |
| Historical/current-fixture distinction without live availability claim | Pass |
| Conservative normalization preserves meaningful URL variations and rejects ambiguous/nonfixture URLs | Pass |
| Deterministic URL/capture IDs, duplicate counts and grouped evidence | Pass |
| No network access, scope mutation or automatic follow-up | Pass |
| GitHub implementation commit and all seven changed blob hashes verified | Pass |
| Regression and pinned Kali workflows | Pass |

## Verification evidence

| Environment | Result | Evidence |
| --- | --- | --- |
| Local isolated Python regression | 240/240, including 22 new tests | `python3 -I -B -m unittest discover -s tests -p 'test_*.py' -q` |
| Hosted repository baseline | 240/240 in 0.780s; 22 new | [Run 50252869495](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50252869495), job 154992261367 |
| Pinned Kali fixture | 240/240 in 0.374s; 22 new | [Run 50252869365](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50252869365), job 154992261286 |

Both hosted workflow job logs contained the successful regression summary
and all 22 new archive tests. The Kali inventory hash matches the M03 pin:
`f461c72a33e9c1df9a1917192ddf5f23722703bb070aa90df81a9ac7da437fb4`.

The implementation introduces a strict offline fixture contract documented
in [archive-inventory.md](archive-inventory.md), a six-record synthetic
fixture (five unique captures, four URL groups), and coverage of meaningful
variation, malformed input, bounds, provenance, old/current classification,
duplicate grouping and no side effects. M13 does not establish actual
archive access, live URL availability, general URL normalization or a
runtime reconnaissance engine. M14 remains planned, not started.
