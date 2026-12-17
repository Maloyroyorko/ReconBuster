# M09 verification — Public provider ingestion

**Owner:** Maloy Roy Orko — Web Security Insights  
**Date:** 2026-12-18  
**Result:** Complete for the synthetic replay scope.

## Evidence

- [Issue #9](https://github.com/Maloyroyorko/ReconBuster/issues/9).
- [Implementation commit a5d9f12](https://github.com/Maloyroyorko/ReconBuster/commit/a5d9f12c74bd448c060067d1253ea1d8c4966fb5), tree `7ca5b2472cc51a82d4bcfc99356c2e9d5ef173ed`.
- Main head and 9/9 added/changed implementation blobs matched the tested local files; no other files changed from M08.
- Local isolated suite: 147/147 passed (24 new provider tests), 0.674s.
- [Hosted baseline job 154547410805](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50122307972/job/154547410805): successful, 147/147, 0.424s, all 24 provider tests pass.
- [Pinned Kali job 154547410790](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50122307975/job/154547410790): successful, 147/147, 0.459s, all 24 provider tests pass. Whole package inventory SHA-256 matches M03: `f461c72a33e9c1df9a1917192ddf5f23722703bb070aa90df81a9ac7da437fb4`.

## Acceptance

- [x] Versioned, bounded offline synthetic replay and fixed provider registry.
- [x] Per-replay simulated quota accounting, missing-key blocking, keyless fixture, explicit rate-limit and failure outcomes, stop without retries.
- [x] M05/M07 record validation, context and provider provenance binding, timestamp validation and separate stale/within-age buckets.
- [x] Exact duplicates detected within/across batches; conflicting identities reject the whole batch without accepting new records from it; deterministic ordering; M06 storage compatibility.
- [x] Offline regression tests, local and both hosted environments pass, main verified and ledger updated.

See [provider-replay.md](provider-replay.md), [test_providers.py](../tests/test_providers.py) and [fixture catalog](../config/fixture-providers.json). No dependency pin or CI policy change was needed.

## Boundary and limitations

Only supplied synthetic response bytes and boolean simulated key presence are accepted. No real providers, live API keys, credential resolution, rate-limit bypass, network, HTTP transport, proxy routing, retries, durable quota manager, actual timeout enforcement, DNS candidate discovery or M10 work. Freshness is an age calculation, not proof of accuracy or current state. Duplicate tracking is per replay, not global correlation. Results do not authorize any operation.
