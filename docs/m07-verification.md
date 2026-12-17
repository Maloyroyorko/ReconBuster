# M07 verification — Adapter SDK and capability registry

**Owner:** Maloy Roy Orko — Web Security Insights  
**Date:** 2026-12-17  
**Result:** Complete for the offline mock result contract.

## Evidence

- [Issue #7](https://github.com/Maloyroyorko/ReconBuster/issues/7)
- [Implementation commit e90c455](https://github.com/Maloyroyorko/ReconBuster/commit/e90c455ecb419e3aaaa950b7894af867e24cb109), tree `ee908e36917934491aa5f35bfc94ccc517511dee`.
- Verified main head and all 8 added/changed implementation blob hashes against the local tested tree; no other files changed from M06.
- Local isolated suite: 99/99 passed, including 22 new adapter tests (0.377s).
- [Hosted baseline job 154389560039](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50077664715/job/154389560039): success, 99/99, 0.422s, all 22 adapter tests pass.
- [Pinned Kali job 154389560419](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50077664438/job/154389560419): success, 99/99, 0.338s, all 22 adapter tests pass. Whole package inventory SHA-256 matches M03: `f461c72a33e9c1df9a1917192ddf5f23722703bb070aa90df81a9ac7da437fb4`.

## Acceptance

- [x] Immutable versioned registry, machine-readable catalog, three fixture-only capabilities and documented eligible/deferred modes.
- [x] Mock output validation: valid, empty, malformed, oversized, failed and blocked states; strict bounded UTF-8 JSON and fixed reason codes.
- [x] M05 record validation, explicit versioning, project/mode/kind binding, deterministic sorting and duplicate-ID rejection. Invalid records never yield partial results.
- [x] M06 compatibility tested by explicitly staging accepted records into a temporary private project store; no automatic persistence or execution.
- [x] Local and both hosted environments pass all tests; GitHub implementation files verified; this report and ledger record the passed gate.

## Boundary and limitations

The [SDK contract](adapter-sdk.md) and [tests](../tests/test_adapters.py) document the exact behavior. The registry is fixed, not a plugin loader or a live capability inventory. Validation operates after bytes are supplied; there is no upstream streaming memory or timeout enforcement. Simulated timeout/failure codes are not real process control. No network, external tool launch, real target data, credentials or M08 network/proxy implementation is present. No pinned dependency or CI policy changes were needed.
