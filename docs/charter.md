# ReconBuster — Project Charter

**Revision:** 1.0  
**Owner:** Maloy Roy Orko — Web Security Insights  
**Decision date:** 2026-12-17 (Asia/Dhaka)  
**Gate:** [M01 — Project charter and owner decisions](../issues/1) ([issue #1](https://github.com/Maloyroyorko/ReconBuster/issues/1))

## 1. Owner decisions and baseline

| Decision | Recorded outcome | Basis |
| --- | --- | --- |
| Project identity | ReconBuster | Owner supplied project name and repository |
| Authorship and credit | Maloy Roy Orko — Web Security Insights | Owner requested full project attribution |
| License | [MIT](../LICENSE) | Owner selected MIT; LICENSE committed and verified |
| Platform | Kali Linux first, CLI-first and local-first | Owner requested Kali-based tooling; architecture plan |
| Runtime | Deterministic and AI-free | Explicit owner requirement; no LLM, ML, embeddings or AI APIs |
| Purpose | Reconnaissance-only; organized, evidence-backed intelligence | Explicit owner decision to exclude vulnerability hunting and exploitation |
| Repository | Public GitHub project, `main` | Existing repository visibility; not a release authorization |
| Workflow | Milestone-by-milestone, owner starts the next gate | Explicit owner instruction on M01 and M02 |

This charter records the product-design scope, not authorization to run any live assessment. There is no approved live target, proxy endpoint, or production assessment in this milestone. Publishing a software release remains a separate M27 owner decision.

## 2. Product mission and boundaries

Provide a unified, deterministic workspace for public-source intelligence, approved offline artifact analysis, and separately authorized non-destructive metadata collection. Normalize observations into application-specific inventories with source, confidence, coverage and timestamps. Produce redacted reports and manual review recommendations.

The first release must not promise exhaustive coverage. Provider access, tool compatibility, historical data, network conditions and program rules limit discovery. Empty findings are not evidence that an application is secure.

### Allowed design capabilities

- Offline analysis with network-disabled fixtures and redacted owner-provided artifacts.
- Permitted public-source metadata and supported public/owner-approved imports.
- Explicitly approved, non-destructive live metadata collection only after policy and adapter acceptance gates.
- Candidate asset inventory distinct from verified scope.
- Normalized per-asset records, references, redacted observations and report outputs.
- Manual security posture and advisory recommendations; distinguish observation from proof.

### Exclusions

- Automated exploitation, vulnerability payload execution, account access, credential attacks or use/validation of exposed secrets.
- Automatic resource claiming, takeover actions, WAF/CDN bypass, unauthorized origin probing, arbitrary proxy rotation or rate-limit evasion.
- Collection of private datasets or unrelated personal contacts; public exposure indicators require minimal redacted evidence.
- State-changing traffic, intrusive fuzzing, unrestricted scope expansion or automatic bounty submissions.
- Unverified adapters, actual public proxy lists, live provider credentials or live assessments in CI.

## 3. Proposed architecture decisions

| Component | Baseline |
| --- | --- |
| Core runtime | Python 3; typed records and deterministic workflow state |
| Data storage | SQLite and versioned JSONL; project/snapshot isolation |
| Tools | Version-pinned and independently tested adapters; no AI-dependent features |
| Execution | Offline/import first, passive public provider adapters by policy, approved active tasks gated |
| Egress | Direct for local fixtures; optional trusted owner-supplied route only after M08 acceptance; fail closed |
| Reporting | Black-and-white PDF and redacted machine-readable exports; no fabricated results |
| Distribution | Reproducible Kali environment, smoke tests, dependency/license inventory; no release claimed before review |

Technology selections are design decisions, not installed or benchmarked components. The owner may approve a documented architecture change at a later gate.

## 4. Design-stage threat model

### Assets and trust boundaries

- Project authorization policy and canonical scope identities.
- Untrusted provider results, files, URLs, HTTP metadata and tool output.
- Local configuration including API token/proxy secret references.
- Normalized inventory, source evidence, logs, report exports and workspace data.
- Repository code, dependencies, tool packages and release artifacts.
- Boundaries: external data into parser, adapter subprocess to permitted egress, evidence store to export, local workspace to public repository.

| Threat | Intended control | Verification milestone |
| --- | --- | --- |
| Scope expansion via name collisions, redirects, shared addresses or stale metadata | Default deny, explicit scope identity, destination review, reason-coded blockers | M04, M11, M14 |
| Tool output interpreted as executable content | Typed parsers, no shell interpolation, bounded files and subprocess isolation | M07, M23 |
| Data/credential leakage | Redact before ordinary logs and exports, restrict evidence, no secret use or repository commits | M17, M21, M23 |
| Untrusted proxy or route fallback | Only owner-approved routes, TLS verification, unsupported/failed required route blocks | M08 |
| Excess requests or disruption | Approved budgets, stop controls, no state-changing or exploit actions | M04, M06, M23 |
| Duplicate, stale or misleading observations | Source provenance, confidence, historical vs current and coverage reason codes | M05, M20, M23 |
| Dependency or package compromise | Versioned tool sources/checksums, license inventory and clean fixture builds | M03, M24 |
| Path traversal or cross-project data mixing | Safe project names, scoped storage and fixture tests | M05, M21, M23 |
| False vulnerability conclusions | Findings are observation/research suggestions; human verification required | M19, M20, M22 |
| Misleading release/coverage claims | Owner release gate, test evidence, unsupported-mode disclosures | M23, M25-M27 |

All controls above are requirements awaiting later implementation and testing; this document does not assert that technical enforcement already exists.

## 5. Completion criteria

M01 is complete when the charter, recorded owner decisions, initial threat model, MIT license and milestone ledger are present and verified on `main`. This milestone is documentation only. Future milestones require corresponding test evidence and explicit owner review where specified.

- [x] Name, credit, MIT license, Kali-first, AI-free and reconnaissance-only scope agreed.
- [x] Product boundaries, proposed architecture and release authorization limitations recorded.
- [x] Design-stage threat model documented.
- [x] Milestone sequencing documented in [milestones.md](milestones.md).

Owner-directed next step: wait for explicit instruction to start M02. Do not start it automatically.
