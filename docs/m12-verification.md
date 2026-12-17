# M12 verification — HTTP and edge fingerprint inventory

**Owner:** Maloy Roy Orko — Web Security Insights  
**Date:** 2026-12-18  
**Result:** Complete for the controlled HTTP/edge fixture scope.

## Evidence

- [Issue #12](https://github.com/Maloyroyorko/ReconBuster/issues/12).
- [Implementation commit f6b7e2b](https://github.com/Maloyroyorko/ReconBuster/commit/f6b7e2b6f2042c7a26b9d19d1da8a7fe869bd2aa), tree `1813b94ba0641d3739c1d71bc44e2ef5ddc4a2f1`.
- Main head and 8/8 added/changed implementation blobs matched tested local files; no other files changed from M11.
- Local isolated suite: 218/218 passed (24 new HTTP/edge tests), 0.891s.
- [Hosted baseline job 154590905556](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50134672272/job/154590905556): successful, 218/218, 0.798s, all 24 HTTP/edge tests pass.
- [Pinned Kali job 154590896318](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50134672348/job/154590896318): successful, 218/218, 0.441s, all 24 HTTP/edge tests pass. Whole package inventory SHA-256 matches M03: `f461c72a33e9c1df9a1917192ddf5f23722703bb070aa90df81a9ac7da437fb4`.

## Acceptance

- [x] Bounded versioned fixture metadata contract; distinguish status classes, redirect and non-redirect responses. No body or raw header values.
- [x] Fixed fictional target catalog; fresh origin M04/M08 checks; redirect destination scope check using original method, missing/unknown/off-scope blocked; never followed.
- [x] Six header presence states and generic content metadata; five edge/technology categories with unknown, unverified or ambiguous fictional provider hints. No confirmed real vendor/vulnerability claim.
- [x] Exact duplicate hints counted; immutable deterministic results; malformed responses rejected atomically; origin metadata retained only on valid blocked redirect.
- [x] Regression tests pass locally and in both hosted environments, main verified and ledger updated.

See [HTTP inventory contract](http-inventory.md) and [test_http_inventory.py](../tests/test_http_inventory.py). No dependency pin or CI policy change was needed.

## Boundary and limitations

M12 is only an in-process fixture inventory. Header presence is not value validation; absent/unknown metadata is not a confirmed weakness. Fictional provider hints are not real fingerprint signatures. No HTTP client, live WAF detection, origin probing, actual redirect following, transport, real authorization verification or M13 archive ingestion.
