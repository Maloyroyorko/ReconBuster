# M10 verification — DNS and candidate assets

**Owner:** Maloy Roy Orko — Web Security Insights  
**Date:** 2026-12-18  
**Result:** Complete for the controlled DNS fixture scope.

## Evidence

- [Issue #10](https://github.com/Maloyroyorko/ReconBuster/issues/10).
- [Implementation commit 86d6304](https://github.com/Maloyroyorko/ReconBuster/commit/86d63042bf4000f49b4582e62ba23d5f380313c4), tree `9dea8e358118ef01880c68adca810af723651c58`.
- Main head and 7/7 added/changed implementation blobs matched the tested local files; no other files changed from M09.
- Local isolated suite: 170/170 passed (23 new DNS tests), 0.661s.
- [Hosted baseline job 154557639153](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50125218119/job/154557639153): successful, 170/170, 0.397s, all 23 DNS tests pass.
- [Pinned Kali job 154557647514](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50125220425/job/154557647514): successful, 170/170, 0.566s, all 23 DNS tests pass. Whole package inventory SHA-256 matches M03: `f461c72a33e9c1df9a1917192ddf5f23722703bb070aa90df81a9ac7da437fb4`.

## Acceptance

- [x] Bounded versioned synthetic DNS metadata contract with six record types and strict fixture-only names/documentation IPv4/IPv6.
- [x] Canonical record and candidate identity, deterministic ordering, duplicates counted, evidence links, explicit TTL freshness and explicit wildcard distinction.
- [x] Wildcard-only records produce no candidates; all candidates remain unreviewed/not_authorized even when names coincide with an eligible synthetic scope rule. No scope mutation or resolver dispatch.
- [x] Atomic rejection of malformed/oversized input; local and both hosted environments pass, main verified and ledger updated.

See [DNS inventory contract](dns-inventory.md), [golden fixture](../tests/fixtures/dns/inventory.json) and [test_dns_inventory.py](../tests/test_dns_inventory.py). No dependency pin or CI policy change was needed.

## Boundary and limitations

M10 is a pure fixture parser and candidate model, not a DNS resolver, enumerator, network collector or evidence of live host existence. Explicit wildcard records are not live wildcard testing. The TTL calculation is synthetic metadata age, not actual resolver-cache status. No automatic M09 extraction or M05/M06 persistence is implemented. No real DNS query, proxy, service observation, scope authorization or M11 work.
