# Kali development fixture (M03)

Owner: **Maloy Roy Orko — Web Security Insights**

This is a minimal development and test fixture, not a finished ReconBuster
installation. It does not contain an operational reconnaissance engine, external
assessment adapters, provider credentials, proxy configurations or real targets.

## Platform and dependencies

The fixture is based on Kali's official `kali-last-release` image for
`linux/amd64`. Kali documents that this image follows its last release
snapshot and that its minimal Docker images do not include the default Kali tool
metapackage. See the [official Kali container documentation](https://www.kali.org/docs/containers/official-kalilinux-docker-images/)
and [image repository](https://hub.docker.com/r/kalilinux/kali-last-release).

The fixture installs Python 3 and its 14 observed dependencies from the image's signed package repositories. All 15 package versions are pinned in [packages.lock](../environment/packages.lock). The base image is pinned by digest, and the complete installed version inventory must match the observed SHA-256. No PyPI packages, third-party scanners, or broad Kali
metapackages are installed. The fixture runs as numeric UID/GID 65534.

The [versioned manifest](../environment/tool-manifest.json) inventories the
development dependencies, sources, licenses, and deferred entries. Python
and embedded SQLite use their upstream [Python license](https://docs.python.org/3/license.html)
and [public-domain SQLite terms](https://www.sqlite.org/copyright.html).
Other packages retain their own licenses; package-level copyright files are
available within the fixture under `/usr/share/doc`. ReconBuster itself remains MIT.

## Rebuild and verify

A Linux x86-64 host with Docker and Python 3.11+ can reproduce the test:

```sh
bash scripts/verify_fixture.sh
```

The script builds without cache, refuses package-inventory drift, then
runs the tests in a network-disabled read-only container. The lock verifies
package-version reproducibility; it does not assert byte-for-byte identical
image layers. Snapshot packages or image digests may eventually be removed by
upstream; if that happens, the build must fail rather than silently unpin.
Updating the dependency lock requires fresh evidence and review.

## Offline checks

```sh
python3 -I -B scripts/check_environment.py
python3 -I -B -m unittest discover -s tests -p 'test_*.py' -v
```

The checker reports present, present-unverified, missing or incompatible,
with required versus optional entries. It reads the local manifest, checks
executable presence without invoking external tools, and reports Python/SQLite
versions from the running standard library. Exit 1 means a required component
is missing/incompatible or the explicitly requested Kali platform check fails.
Optional missing entries do not fail the fixture. A present tool is not a
verified adapter. `--require-kali` enforces Kali on x86-64 and exact observed Python and SQLite versions.

The [initial hosted fixture run](https://github.com/Maloyroyorko/ReconBuster/actions/runs/49892178730) observed Kali 2026.4, Python 3.14.10, SQLite 3.54.1 and dpkg 1.23.12+kali1. The hosted workflow uses a read-only checkout token, an unprivileged container,
network-disabled runtime commands, dropped Linux capabilities and a read-only
repository mount. Building the fixture requires retrieving the official image
and apt packages; the offline test stage does not have network access.

## Scope and limitations

No runtime adapters, attack-surface collection, real-target communication, network
policy or proxy routing is added here. Future tool choices need their own
version, licensing and adapter compatibility reviews. This fixture is Linux
amd64 only; ARM, bare metal, WSL, other distributions and packaging are not
validated. Use versioned evidence, not discovery claims.
