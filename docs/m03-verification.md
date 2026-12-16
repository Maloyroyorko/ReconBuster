# M03 — Kali environment and tool manifest verification

**Owner:** Maloy Roy Orko — Web Security Insights  
**Date:** 2026-12-17 (Asia/Dhaka)  
**Gate:** [Issue #3](https://github.com/Maloyroyorko/ReconBuster/issues/3)

## Acceptance

| Requirement | Evidence | Result |
| --- | --- | --- |
| Clean reproducible Kali fixture build | Official Kali amd64 digest pinned; initial clean build and independently rebuilt exact package lock matched | Pass |
| Dependency versions and sources | Manifest and 15 added package pins; signed Kali snapshot packages, full installed package inventory hash | Pass |
| Dependency licenses | Direct development dependency license/source references, observed host tools, and installed package-specific copyright paths | Pass |
| Missing/incompatible tools reported | Required absence and incompatible version fail; optional missing reported; real Kali fixture missing git, jq, sqlite3 CLI | Pass |
| Offline test evidence | 16/16 local tests and 16/16 Kali tests on the locked rebuild | Pass |
| GitHub verification and status | 27/27 locked-build tree blob hashes matched local files; README and milestone ledger updated | Pass |

## Observations

| Component | Observed version |
| --- | --- |
| Kali release and platform | 2026.4; linux/amd64 |
| Python interpreter | 3.14.10 |
| python3 Debian package | 3.14.8-1 |
| SQLite library | 3.54.1 |
| libsqlite3-0 package | 3.54.1-2 |
| dpkg package | 1.23.12+kali1 |
| Build host Docker | 29.4.2 |
| Build host Bash | 5.3.9(1)-release |
| Build host sort | uutils coreutils 0.10.0 |
| Build host Python | 3.14.4 |

Official image reference:

```text
kalilinux/kali-last-release@sha256:b09160bee24f9245b079960ea699e5160177c76b3032d90db1180c4820aa7e40
```

Full sorted package-version inventory SHA-256 in **both** clean builds:

```text
f461c72a33e9c1df9a1917192ddf5f23722703bb070aa90df81a9ac7da437fb4
```

The [Kali fixture guide](kali-environment.md) documents reproduction. Build
and verify with `bash scripts/verify_fixture.sh` on a suitable Linux host with
Docker and Python; runtime container verification uses `--network none`,
read-only filesystem, read-only checkout mount, no capabilities, no new
privileges, and unprivileged UID/GID.

## Actual GitHub Actions evidence

1. [Initial fixture commit 259a98b](https://github.com/Maloyroyorko/ReconBuster/commit/259a98bb3586564f78c815e795a3e90fc88e9cd3),
   [Kali run 49892178730](https://github.com/Maloyroyorko/ReconBuster/actions/runs/49892178730):
   success, 13/13 offline tests, image digest/package inventory observed.
2. [Locked fixture commit 1dae16b](https://github.com/Maloyroyorko/ReconBuster/commit/1dae16bde94949694562a7c6878c998b0312abb8),
   [Kali run 49892660639](https://github.com/Maloyroyorko/ReconBuster/actions/runs/49892660639),
   [job 153757496941](https://github.com/Maloyroyorko/ReconBuster/actions/runs/49892660639/job/153757496941):
   success; locked rebuild produced exactly the same full package-version
   inventory hash, and the logs reported 16/16 offline tests passing.
   [Repository baseline run](https://github.com/Maloyroyorko/ReconBuster/actions/runs/49892660499)
   also succeeded. The 27 file hashes on main matched the local tree.
3. Local Debian Python 3.12.16: 16/16 tests passed. Local Docker was unavailable;
   the Kali build evidence comes from GitHub's hosted runner, not local Docker.

## Limitations and decisions

Only the minimal development environment is verified. The three optional
executables git, jq, and sqlite3 CLI were absent in the fixture and are
explicitly deferred; Python provides the SQLite library. The manifest
records direct development tool licensing and references per-package copyright
notices rather than claiming a complete transitive license audit or SBOM.

Version-inventory equality is not bit-for-bit image equality. The pinned image
and exact package versions rely on upstream availability; a missing pin or
drift must fail the build. Kali amd64 was validated, not other architectures.
CI emitted a checkout action Node 20 deprecation warning while successfully
running under Node 24; action maintenance is an open follow-up.

No real target requests, reconnaissance tools, live adapters, provider
credentials, proxy lists, or M04 authorization/scope work occurred. No release
or operational runtime is claimed.

M04 remains planned and requires explicit owner instruction.
