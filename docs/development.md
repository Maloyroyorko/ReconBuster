# Development baseline

Owner: **Maloy Roy Orko — Web Security Insights**.

## Repository layout

| Path | Purpose |
| --- | --- |
| `src/reconbuster/` | Reserved Python source namespace; M02 has no runtime. |
| `config/` | Reserved configuration documentation; no live configuration. |
| `tests/` | Standard-library tests. |
| `tests/fixtures/` | Reserved for deterministic synthetic artifacts only. |
| `docs/` | Charter, development instructions and gate evidence. |
| `.github/` | Issue/PR templates and baseline CI. |

## Smoke test

Run from the repository root with Python 3.11 or newer:

```sh
python3 -I -B -m unittest discover -s tests -p 'test_*.py' -v
```

No package installation, reconnaissance tools, provider keys, proxy settings or
target access are needed. The tests inspect repository metadata and files only.
The GitHub Actions workflow uses an Ubuntu hosted runner solely for this baseline
test; this is not Kali compatibility evidence. Checkout requires ordinary GitHub
infrastructure; the smoke suite itself performs no network calls. CI grants only
read access to repository contents and does not persist checkout credentials.

The Python version floor is selected for standard-library TOML parsing, not a
validated Kali support matrix. M03 is responsible for Kali reproducibility and
the actual tool manifest. Packaging and a runnable CLI are later gates.

See the [milestone ledger](milestones.md) and [security policy](../SECURITY.md).
