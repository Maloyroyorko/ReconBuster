# M14 verification — Content and crawl inventory

**Owner:** Maloy Roy Orko — Web Security Insights  
**Date:** 2026-12-18  
**Issue:** [#14](https://github.com/Maloyroyorko/ReconBuster/issues/14)  
**Implementation:** [cb750e8ab6847586d727a74f7609cb820a352a80](https://github.com/Maloyroyorko/ReconBuster/commit/cb750e8ab6847586d727a74f7609cb820a352a80)  
**Tree:** `d1881d7c54c081b9717705cad1d9ea60497f8c38`

## Acceptance checks

| Criterion | Result |
| --- | --- |
| Versioned bounded controlled fixture page and link metadata | Pass |
| Exact approved fictional path/method pairs and relationships only | Pass |
| Explicit source GET observation, valid project and time provenance | Pass |
| Deterministic record and evidence IDs, grouped evidence, duplicate count | Pass |
| Atomic rejection of unknown or malformed metadata; no requests or navigation | Pass |
| Seven changed GitHub implementation blobs verified against local hashes | Pass |
| Local regression and both hosted CI workflows | Pass |

## Verification evidence

| Environment | Result | Evidence |
| --- | --- | --- |
| Local isolated Python regression | 262/262, 22 new tests | `python3 -I -B -m unittest discover -s tests -p 'test_*.py' -q` |
| Hosted repository baseline | 262/262 in 0.814s, 22 new | [Run 50254410311](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50254410311), job 154997310634 |
| Pinned Kali fixture | 262/262 in 0.483s, 22 new | [Run 50254410391](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50254410391), job 154997310581 |

Both hosted job logs showed all 22 new tests and successful regression
summaries. Kali inventory matches the M03 pin:
`f461c72a33e9c1df9a1917192ddf5f23722703bb070aa90df81a9ac7da437fb4`.

The [contract](content-inventory.md) intentionally restricts inputs to a
fixed fictional catalog and exact link relationships. Seven supplied rows
produce five records, six distinct evidence records and one duplicate.
There is no actual crawler or content fetcher, general HTML parser,
network transport, scope promotion or automatic follow-up. M15 is not started.
