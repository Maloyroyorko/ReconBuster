# M02 — Repository baseline verification

**Owner:** Maloy Roy Orko — Web Security Insights  
**Date:** 2026-12-17 (Asia/Dhaka)  
**Gate:** [Issue #2](https://github.com/Maloyroyorko/ReconBuster/issues/2)

## Acceptance

| Requirement | Actual evidence | Result |
| --- | --- | --- |
| README and MIT license retained, credited | README and original LICENSE checked; license Git blob unchanged | Pass |
| Repository structure and development metadata | Source namespace, config/fixture documentation, pyproject.toml, .editorconfig, .gitignore | Pass |
| Contribution and security policies | CONTRIBUTING.md and SECURITY.md | Pass |
| Issue templates and PR checklist | .github/ISSUE_TEMPLATE and .github/pull_request_template.md | Pass |
| Documented offline CI smoke tests | tests/test_baseline.py, docs/development.md and active .github/workflows/baseline.yml | Pass |
| Verify published changes | Main pointed to the baseline commit; all 18 Git blob hashes matched local tested files | Pass |
| Record real test outcomes and status | 6/6 local tests passed and hosted CI job succeeded; ledger and README updated | Pass |

## Reproduction and evidence

Baseline commit: [fc650012a003b0b7333f339a20cdaca487f3408b](https://github.com/Maloyroyorko/ReconBuster/commit/fc650012a003b0b7333f339a20cdaca487f3408b).

Local Python 3.12.16, from repository root:

```sh
python3 -I -B -m unittest discover -s tests -p 'test_*.py' -v
```

Actual result: six tests ran, all passed. Exit code 0.

- Required files and metadata
- MIT license and owner credit
- 28-gate ledger and README status consistency
- Python project metadata
- Local-data ignore rules
- Documented offline CI command and least-privilege settings

GitHub Actions [run 49885350796](https://github.com/Maloyroyorko/ReconBuster/actions/runs/49885350796), [job 153731683182](https://github.com/Maloyroyorko/ReconBuster/actions/runs/49885350796/job/153731683182): completed, success. The checkout and offline smoke test steps both reported success through the Actions API.

The original MIT license and M01 charter were not modified. The baseline workflow uses an Ubuntu hosted runner and pinned checkout; no Kali setup, external tool installation, live reconnaissance, credentials, proxy list ingestion or real-target requests occurred. The smoke tests verify repository invariants, not runtime security or functionality. Git ignore rules do not guarantee that secrets cannot be committed.

## Handoff

M02 is complete. M03 is planned and requires the owner's explicit instruction.
