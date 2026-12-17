# M11 verification — Authorized DNS and service observations

**Owner:** Maloy Roy Orko — Web Security Insights  
**Date:** 2026-12-18  
**Result:** Complete for the controlled local fixture scope.

## Evidence

- [Issue #11](https://github.com/Maloyroyorko/ReconBuster/issues/11).
- [Implementation commit b53c677](https://github.com/Maloyroyorko/ReconBuster/commit/b53c67794961c63e32992bece1c1df1fb24d90a0), tree `089cdf9cb85e5e49621a5da69a1006255d061250`.
- Main head and 8/8 added/changed implementation blobs matched tested local files; no other files changed from M10.
- Local isolated suite: 194/194 passed (24 new observation tests), 0.790s.
- [Hosted baseline job 154581816083](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50132077170/job/154581816083): successful, 194/194, 1.274s, all 24 observation tests pass.
- [Pinned Kali job 154581816383](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50132077141/job/154581816383): successful, 194/194, 0.608s, all 24 observation tests pass. Whole package inventory SHA-256 matches M03: `f461c72a33e9c1df9a1917192ddf5f23722703bb070aa90df81a9ac7da437fb4`.

## Acceptance

- [x] Controlled local DNS/service fixtures, fixed fictional targets and metadata-only output.
- [x] Fresh M04 scope reevaluation and M08 route checks before mock response processing; excluded, expired, unknown or unsupported operations block; no candidate follow-up.
- [x] Bounded per-plan attempt budget, counted eligible attempts including failures, no retries/fallback; stop on exhausted budget or failed response; strict context and metadata validation.
- [x] DNS owner binding, wildcard rejection, TTL freshness retained; service endpoints bound to fixed selectors; no product banners, credentials, bodies or HTTP fingerprinting.
- [x] Regression suite passes locally and both hosted environments, main verified and ledger updated.

See [controlled observations contract](service-observations.md) and [test_service_observations.py](../tests/test_service_observations.py). No dependency pin or CI policy change was needed.

## Boundary and limitations

M11 is a purely in-process fixture plan. Scope selectors are fictional compatibility keys, not real DNS permission or network authorization. Quota is per invocation, not a durable or live request budget. There is no resolver, socket, service probing, actual transport, real authorization verification, automatic follow-up, or HTTP/edge fingerprint inventory. M12 has not started.
