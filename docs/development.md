# Development baseline

Owner: **Maloy Roy Orko — Web Security Insights**.

## Repository layout

| Path | Purpose |
| --- | --- |
| `src/reconbuster/` | Development namespace; M04 pure offline scope evaluator, no live runtime. |
| `config/` | Versioned scope-policy documentation; no live configuration. |
| `tests/` | Standard-library tests. |
| `environment/` | Pinned Kali fixture and dependency manifest. |
| `scripts/` | Development-only presence checks and fixture verification. |
| `tests/fixtures/` | Deterministic synthetic scope and future fixture artifacts. |
| `docs/` | Charter, development instructions and gate evidence. |
| `.github/` | Issue/PR templates and baseline CI. |

## Smoke test

Run from the repository root with Python 3.11 or newer:

```sh
python3 -I -B -m unittest discover -s tests -p 'test_*.py' -v
```

No package installation, reconnaissance tools, provider keys, proxy settings or
target access are needed. Tests inspect repository metadata, fixture records and pure scope decisions; no target access occurs.
The GitHub Actions workflow uses an Ubuntu hosted runner solely for this baseline
test; this is not Kali compatibility evidence. Checkout requires ordinary GitHub
infrastructure; the smoke suite itself performs no network calls. CI grants only
read access to repository contents and does not persist checkout credentials.

The Python version floor is selected for standard-library TOML parsing. See the [Kali development fixture](kali-environment.md) and [tool manifest](../environment/tool-manifest.json) for the separate M03 build, version inventory and supported fixture platform. The baseline Ubuntu job is not Kali evidence. Packaging and a runnable CLI are later gates.

See the [offline scope policy](scope-policy.md) for M04 decisions and synthetic dispatch tests.

See the [milestone ledger](milestones.md) and [security policy](../SECURITY.md).
