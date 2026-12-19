# Development baseline

Owner: **Maloy Roy Orko — Web Security Insights**.

## Repository layout

| Path | Purpose |
| --- | --- |
| `src/reconbuster/` | Development namespace; pure offline scope, observation model and synthetic SQLite fixture store mock adapter result SDK, offline route policy and synthetic provider replay, DNS fixture inventory scope-gated observation fixtures HTTP/edge metadata fixtures and archive inventory fixtures, no live runtime. |
| `config/` | Versioned scope-policy documentation and offline fixture capability catalog; no live configuration. |
| `tests/` | Standard-library tests. |
| `schemas/` | Versioned synthetic observation JSON Schema documents. |
| `environment/` | Pinned Kali fixture and dependency manifest. |
| `scripts/` | Development-only presence checks and fixture verification. |
| `tests/fixtures/` | Deterministic synthetic scope and observation fixture artifacts. |
| `docs/` | Charter, development instructions and gate evidence. |
| `.github/` | Issue/PR templates and baseline CI. |

## Smoke test

Run from the repository root with Python 3.11 or newer:

```sh
python3 -I -B -m unittest discover -s tests -p 'test_*.py' -v
```

No package installation, reconnaissance tools, provider keys, proxy settings or
target access are needed. Tests inspect repository metadata, fixture records, pure scope decisions observation validation/migration and temporary SQLite fixture storage mock adapter result contracts, in-process route fixtures synthetic provider responses DNS fixture metadata scope-gated observation fixtures HTTP/edge metadata fixtures and archive inventory fixtures; no target access occurs.
The GitHub Actions workflow uses an Ubuntu hosted runner solely for this baseline
test; this is not Kali compatibility evidence. Checkout requires ordinary GitHub
infrastructure; the smoke suite itself performs no network calls. CI grants only
read access to repository contents and does not persist checkout credentials.

The Python version floor is selected for standard-library TOML parsing. See the [Kali development fixture](kali-environment.md) and [tool manifest](../environment/tool-manifest.json) for the separate M03 build, version inventory and supported fixture platform. The baseline Ubuntu job is not Kali evidence. Packaging and a runnable CLI are later gates.

See [archive inventory](archive-inventory.md) for M13 historical/current fixture distinctions and normalized URL metadata.

See [HTTP inventory](http-inventory.md) for M12 controlled status, redirect and uncertain edge metadata.

See [controlled service observations](service-observations.md) for M11 local scope and budget enforcement.

See [DNS fixture inventory](dns-inventory.md) for M10 DNS metadata and candidate asset contracts.

See [provider replay](provider-replay.md) for M09 synthetic provider ingestion and quota accounting.

See the [network policy](network-policy.md) for M08 fail-closed fixture routing.

See the [adapter SDK](adapter-sdk.md) for M07 mock result validation and capability registry.

See the [fixture workflow and local storage](workflow-storage.md) for M06 transactions and recovery.

See the [observation model](observation-model.md) for M05 record contracts, IDs and migration.

See the [offline scope policy](scope-policy.md) for M04 decisions and synthetic dispatch tests.

See the [milestone ledger](milestones.md) and [security policy](../SECURITY.md).

See [content inventory](content-inventory.md) for the M14 closed-world page and link metadata fixture contract.

See [artifact inventory](artifact-inventory.md) for M15 fixed specimen hashes, annotation labels and source provenance.

See [API and identity inventory](api-identity-inventory.md) for M16 fixed synthetic contract/HAR metadata and value redaction.

See [exposure inventory](exposure-inventory.md) for M17 fixed fictional repository metadata and pre-labeled indicator redaction.

See [cloud context inventory](cloud-context-inventory.md) for M18 fixed fictional owner-export, role-contact and advisory context metadata.

See [posture inventory](posture-inventory.md) for M19 fixed fictional header, TLS and DNS review observations.

See [correlation inventory](correlation-inventory.md) for M20 fixed fictional graph, evidence links and coverage states.

See [fixture vault](fixture-vault.md) for M21 project-isolated canonical redacted bundle export and private local publication.

See [fixture reporting](fixture-reporting.md) for M22 branded PDF and static offline dashboard from redacted M21 data.

See [fixture benchmark](fixture-benchmark.md) for the M23 test-only authorization and reporting benchmark.
