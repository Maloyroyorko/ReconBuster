# M08 verification — Network policy and proxy configuration

**Owner:** Maloy Roy Orko — Web Security Insights  
**Date:** 2026-12-17  
**Result:** Complete for the offline controlled route fixture scope.

## Evidence

- [Issue #8](https://github.com/Maloyroyorko/ReconBuster/issues/8).
- [Implementation commit 2dabc4c](https://github.com/Maloyroyorko/ReconBuster/commit/2dabc4c514600d3898438f8aa8625a7863a15e40), tree `755bb3894fac9b652b4af0d1c431c1cb53a145ab`.
- Main head and 10/10 added/changed implementation files verified by Git blob hashes against the tested local tree. No other files changed from M07.
- Local isolated suite: 123/123 passed (24 new routing tests), 0.396s.
- [Hosted baseline job 154397835804](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50079997397/job/154397835804): 123/123 passed, 0.279s, all 24 routing tests pass.
- [Pinned Kali job 154397836273](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50079997488/job/154397836273): 123/123 passed, 0.321s, all 24 routing tests pass. Whole package inventory SHA-256 matches M03: `f461c72a33e9c1df9a1917192ddf5f23722703bb070aa90df81a9ac7da437fb4`.

## Acceptance

- [x] Strict versioned synthetic routing policy, disabled by default; direct fixture explicitly selected; required fixture route explicitly approved; TLS verification flag mandatory.
- [x] Fresh M04 scope evaluation and M07 capability check before mock lookup; missing, invalid, unapproved, unsupported and failed routes block.
- [x] In-process fixture responses for HTTP, HTTPS and SOCKS5 labels; required-route failure never falls back to another route or direct even when available. Simulated timeout, TLS failure, authentication failure and credential-reference mismatch block.
- [x] No raw targets, route IDs, credentials, references or configuration in result records or emitted logs; real endpoints/credential values rejected; ambient proxy environment ignored.
- [x] All local and hosted baseline/pinned Kali tests pass; main implementation verified and ledger updated.

See [network-policy.md](network-policy.md) and [test_routing.py](../tests/test_routing.py) for exact contracts and regression evidence. No dependency pin or CI policy changes were needed.

## Boundary and limitations

The policy uses an in-process mock route table, not a real proxy server, connection, protocol handshake, TLS implementation, watchdog or secret storage. Configuration accepts only opaque synthetic route and credential references. The mock's approval and success flags are not authorization or evidence of real connection security. No real proxy ingestion, endpoint, credential handling, transmission, proxy rotation, live assessment or M09 provider ingestion is implemented.
