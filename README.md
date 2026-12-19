<div align="center">

# ReconBuster

**Unified Web Reconnaissance Orchestrator**

Kali-first · Deterministic · AI-free · Local-first

**Created and maintained by Maloy Roy Orko — Web Security Insights**

[![License: MIT](https://img.shields.io/badge/License-MIT-111111.svg)](LICENSE)
[![Status: Planning](https://img.shields.io/badge/Status-Planning-555555.svg)](#development-status)
[![Runtime: No AI](https://img.shields.io/badge/Runtime_No_AI-111111.svg)](#design-principles)

</div>

> **Development status:** Offline fixture storage, adapter SDK, routing policy, provider replay, DNS inventory, scope-gated observations, HTTP/edge fixtures, archive inventory, content inventory, artifact inventory, API/identity fixture inventory, exposure metadata, cloud context inventory, posture inventory, fixture correlation inventory, fixture export/vault and fixture reporting verified. This README documents the planned architecture and capabilities, not an installed or operational reconnaissance engine. No live assessment capability has been implemented or tested.

## Overview

ReconBuster is a proposed, modular reconnaissance and attack-surface intelligence platform for authorized web application security assessments and bug bounty research. It will combine public intelligence, approved offline artifacts, and explicitly authorized, bounded active observations into one structured application-specific workspace.

Unlike a simple collection of scanning scripts, ReconBuster will use deterministic workflows, normalized records, evidence provenance, conditional task selection and deduplication to organize useful reconnaissance information. The system will distinguish observed facts, candidate assets, inferred technologies, configuration observations and items requiring human verification.

ReconBuster is **reconnaissance-only**. It will not automatically exploit vulnerabilities, authenticate with discovered credentials, bypass protective infrastructure, claim third-party resources, or submit bug bounty findings.

## Design principles

- **Kali-first:** develop and validate a minimal local Kali Linux environment before expanding compatibility.
- **No AI runtime:** no language models, machine-learning classifiers, embeddings, or AI API requirements.
- **Local-first:** structured local datasets, deterministic workflow state, and encrypted or access-controlled evidence as appropriate.
- **Evidence-driven:** each observation retains its source, collection timestamp, confidence and applicable limitations.
- **Scope-aware:** candidate assets do not automatically become authorized targets; every live task must satisfy an explicit policy.
- **Resumable and modular:** independent adapters, reason-coded task results, checkpoints and version-pinned dependencies.
- **Privacy-conscious:** redact credential and sensitive-data indicators before ordinary logs, exports and reports.

## Planned capabilities

| Area | Intended coverage |
| --- | --- |
| Public intelligence | Domain and organization metadata, certificate transparency, historical DNS, archives and public provider observations |
| Asset inventory | Passive candidates, authorized subdomain observations, DNS records, approved service metadata, IPv4 and IPv6 |
| Infrastructure | HTTP, TLS, redirects, technology fingerprints, CDN/WAF, reverse proxy and load-balancer indicators |
| URL and content intelligence | Historical URLs, approved links and resources, sitemap and robots metadata, management-interface indicators |
| JavaScript | Approved client asset inventory, content hashes, offline parsing, comments, route references and dependency indicators |
| API and identity | Published or provided API schemas, endpoint and parameter metadata, OAuth/OIDC/SAML and session architecture indicators |
| Exposure review | Redacted potential secret indicators from approved artifacts and repositories, public security role contacts, authorized cloud metadata |
| Security posture | Observable security headers, CSP, cookies, TLS, and potential dangling DNS indicators; advisory context and manual review recommendations |
| Evidence and reporting | Unique per-application and per-asset inventories, source attribution, coverage state, change comparisons and branded PDF reports |

## Intended architecture

```
CLI / local dashboard
        |
Policy and deterministic workflow state
        |
Public / import adapters     Approved live observation adapters
        |                             |
        +-------- Observation --------+
                     |
          Normalization and correlation
                     |
             Local evidence store
                     |
       Unique records and redacted reports
```

The planned initial stack is Python 3, typed schemas, SQLite, JSONL, isolated external-tool adapters and offline PDF rendering. Each tool or provider requires its own tested compatibility contract. No tool is considered supported merely because it appears in the design.

### Operating modes

| Mode | Intended behavior |
| --- | --- |
| Offline / import | Analyze provided artifacts and synthetic data without network calls |
| Passive | Collect approved public-source intelligence through supported providers or imports |
| Authorized active | Collect bounded metadata only from assets and request types explicitly permitted by policy |
| Review | Inspect evidence, confidence, coverage and suggestions without automatically confirming vulnerabilities |

The first development stages prioritize offline and synthetic fixtures. No live assessment adapter is to be enabled until its scope, limits, data-handling behavior and acceptance tests are verified.

### Tool ecosystem

The [M13 archive fixture inventory](docs/archive-inventory.md) distinguishes historical and supplied current records without fetching. The [M12 HTTP and edge fixture inventory](docs/http-inventory.md) models metadata, redirects and uncertain edge hints only. The [M11 controlled DNS and service observations](docs/service-observations.md) use scope-gated, budgeted local fixtures only. The [M10 DNS fixture inventory](docs/dns-inventory.md) models controlled DNS metadata and non-authorized candidates. The [M09 synthetic provider replay](docs/provider-replay.md) models offline response ingestion; no real provider is supported. The planned adapter catalog will evaluate complementary tools and providers grouped by capability: DNS and public datasets, HTTP/TLS metadata, approved link inventory, offline JavaScript and artifact analysis, published API schemas, component advisories, and report generation. Exact versions, licenses, API limits, compatibility and permitted modes will be recorded in the tested adapter manifest.

Third-party tools retain their own licenses and terms. ReconBuster's MIT license does not relicense third-party tools, datasets, or services.

### Proxy configuration

The [M08 offline route policy](docs/network-policy.md) models only in-process fixture routes, not actual proxies. A future approved-egress configuration may support trusted HTTP, HTTPS and SOCKS5 proxies where the adapter supports them. Routing is disabled by default; a configured required route must fail closed rather than silently falling back. No automatic public proxy-list ingestion, route rotation to evade safeguards, or credential disclosure to public relays is planned. Proxy secrets and provider credentials must remain outside source control.

## Planned output organization

Each project will have its own versioned local workspace, separate from the Git repository.

```
results/<application>/<run-id>/
├── manifest.json
├── inventory.sqlite
├── coverage.jsonl
├── assets/
├── observations/
├── evidence-redacted/
├── reports/
├── exports/
└── logs-redacted/
```

The system will preserve provenance and distinguish historical records from current observations. It will generate application and per-asset inventory views, deduplicated records, redacted JSON/JSONL/CSV exports, and PDF summaries.

Reports will use a black-and-white Web Security Insights design, including realistic coverage totals, uncertainty and explicit limitations. Potential indicators are not verified vulnerabilities.

## Development status

**Status: 23 of 28 milestones completed (82.1% by gate count).** M01–M23 are complete; no operational runtime is implemented. M02's [baseline verification](docs/m02-verification.md) and [issue #2](https://github.com/Maloyroyorko/ReconBuster/issues/2) record the passing offline smoke suite. M03 verified the [pinned Kali development fixture](docs/kali-environment.md) and [dependency manifest](environment/tool-manifest.json); [verification evidence](docs/m03-verification.md) and [issue #3](https://github.com/Maloyroyorko/ReconBuster/issues/3) record the results. M04's [offline scope evaluator](docs/scope-policy.md) is verified: 36/36 tests passed locally, on the hosted baseline, and inside the pinned Kali fixture after registry recovery ([M04 verification](docs/m04-verification.md), [issue #4](https://github.com/Maloyroyorko/ReconBuster/issues/4)). M05 verified [versioned observation schemas, stable IDs, provenance, sensitivity and explicit migration](docs/observation-model.md); 58/58 tests passed locally, on the hosted baseline and within the pinned Kali fixture ([M05 evidence](docs/m05-verification.md), [issue #5](https://github.com/Maloyroyorko/ReconBuster/issues/5)). M06 verified [offline workflow state and SQLite storage](docs/workflow-storage.md); 77/77 tests passed locally, on the hosted baseline and in the pinned Kali fixture, including interrupted transaction recovery and replay ([M06 evidence](docs/m06-verification.md), [issue #6](https://github.com/Maloyroyorko/ReconBuster/issues/6)). M07 verified the [offline mock adapter SDK and capability registry](docs/adapter-sdk.md); 99/99 tests passed locally, on the hosted baseline and in pinned Kali ([M07 evidence](docs/m07-verification.md), [issue #7](https://github.com/Maloyroyorko/ReconBuster/issues/7)). M08 verified the [offline network policy and mock proxy configuration](docs/network-policy.md); 123/123 tests passed locally, on the hosted baseline and in pinned Kali ([M08 evidence](docs/m08-verification.md), [issue #8](https://github.com/Maloyroyorko/ReconBuster/issues/8)). M09 verified [synthetic provider replay](docs/provider-replay.md) with quotas, failure and duplicate handling; 147/147 tests passed locally, on the hosted baseline and in pinned Kali ([M09 evidence](docs/m09-verification.md), [issue #9](https://github.com/Maloyroyorko/ReconBuster/issues/9)). M10 verified [controlled DNS metadata and candidate assets](docs/dns-inventory.md); 170/170 tests passed locally, on the hosted baseline and in pinned Kali ([M10 evidence](docs/m10-verification.md), [issue #10](https://github.com/Maloyroyorko/ReconBuster/issues/10)). M11 verified [scope-gated and budgeted local DNS/service observations](docs/service-observations.md); 194/194 tests passed locally, on the hosted baseline and in pinned Kali ([M11 evidence](docs/m11-verification.md), [issue #11](https://github.com/Maloyroyorko/ReconBuster/issues/11)). M12 verified [controlled HTTP and uncertain edge metadata](docs/http-inventory.md); 218/218 tests passed locally, on the hosted baseline and in pinned Kali ([M12 evidence](docs/m12-verification.md), [issue #12](https://github.com/Maloyroyorko/ReconBuster/issues/12)). M13 verified [controlled historical and current-fixture URL inventory](docs/archive-inventory.md); 240/240 tests passed locally, on the hosted baseline and in pinned Kali ([M13 evidence](docs/m13-verification.md), [issue #13](https://github.com/Maloyroyorko/ReconBuster/issues/13)). M14 verified [closed-world content and link metadata](docs/content-inventory.md); 262/262 tests passed locally, on the hosted baseline and in pinned Kali ([M14 evidence](docs/m14-verification.md), [issue #14](https://github.com/Maloyroyorko/ReconBuster/issues/14)). M15 verified [fixed JavaScript and artifact specimen metadata](docs/artifact-inventory.md); 285/285 tests passed locally, on the hosted baseline and in pinned Kali ([M15 evidence](docs/m15-verification.md), [issue #15](https://github.com/Maloyroyorko/ReconBuster/issues/15)). M16 verified [fixed contract and HAR fixture maps](docs/api-identity-inventory.md); 309/309 tests passed locally, on the hosted baseline and in pinned Kali ([M16 evidence](docs/m16-verification.md), [issue #16](https://github.com/Maloyroyorko/ReconBuster/issues/16)). M17 verified [fixed synthetic repository and exposure metadata](docs/exposure-inventory.md); 335/335 tests passed locally, on the hosted baseline and in pinned Kali ([M17 evidence](docs/m17-verification.md), [issue #17](https://github.com/Maloyroyorko/ReconBuster/issues/17)). M18 verified [fixed fictional cloud, role-contact and advisory context metadata](docs/cloud-context-inventory.md); 362/362 tests passed locally, on the hosted baseline and in pinned Kali ([M18 evidence](docs/m18-verification.md), [issue #18](https://github.com/Maloyroyorko/ReconBuster/issues/18)). M19 verified [fixed fictional posture review metadata](docs/posture-inventory.md); 389/389 tests passed locally, on the hosted baseline and in pinned Kali ([M19 evidence](docs/m19-verification.md), [issue #19](https://github.com/Maloyroyorko/ReconBuster/issues/19)). M20 verified [fixed fictional graph, evidence correlation and coverage](docs/correlation-inventory.md); 417/417 tests passed locally, on the hosted baseline and in pinned Kali ([M20 evidence](docs/m20-verification.md), [issue #20](https://github.com/Maloyroyorko/ReconBuster/issues/20)). M21 verified [isolated redacted fixture exports and private local publication](docs/fixture-vault.md); 445/445 tests passed locally, on the hosted baseline and in pinned Kali ([M21 evidence](docs/m21-verification.md), [issue #21](https://github.com/Maloyroyorko/ReconBuster/issues/21)). M22 verified [monochrome PDF and static dashboard fixture reporting](docs/fixture-reporting.md); 460/460 tests passed locally, on the hosted baseline and in pinned Kali ([M22 evidence](docs/m22-verification.md), [issue #22](https://github.com/Maloyroyorko/ReconBuster/issues/22)). M23 verified the [fixed offline fixture benchmark](docs/fixture-benchmark.md): 52/52 exact classifications per round, three identical rounds, zero prohibited side effects, and 464/464 local and both hosted regression tests ([evidence](docs/m23-verification.md), [issue #23](https://github.com/Maloyroyorko/ReconBuster/issues/23)). M24 remains planned. See the [live milestone ledger](docs/milestones.md), [project charter](docs/charter.md) and [M01 evidence issue](https://github.com/Maloyroyorko/ReconBuster/issues/1). Implementation gates require actual implementation, appropriate tests, documentation and review evidence.

| ID | Milestone | Status |
| --- | --- | --- |
| M01 | Charter and owner decisions | Complete |
| M02 | Repository baseline | Complete |
| M03 | Kali environment and tool manifest | Complete |
| M04 | Authorization and scope engine | Complete |
| M05 | Observation model and schemas | Complete |
| M06 | Workflow state and local storage | Complete |
| M07 | Adapter SDK and capability registry | Complete |
| M08 | Network policy and proxy configuration | Complete |
| M09 | Public provider ingestion | Complete |
| M10 | DNS and candidate assets | Complete |
| M11 | Authorized DNS and service observations | Complete |
| M12 | HTTP and edge fingerprint inventory | Complete |
| M13 | Historical URL and archive inventory | Complete |
| M14 | Content and crawl inventory | Complete |
| M15 | JavaScript and artifact inventory | Complete |
| M16 | Parameter, API and identity maps | Complete |
| M17 | Exposure and repository metadata | Complete |
| M18 | Cloud, contacts and advisory maps | Complete |
| M19 | Posture and takeover indicators | Complete |
| M20 | Correlation, asset graph and coverage | Complete |
| M21 | Per-application exports and evidence vault | Complete |
| M22 | PDF reports and dashboard | Complete |
| M23 | Regression and fixture benchmark | Complete |
| M24 | Security hardening and packaging | Planned |
| M25 | Alpha owner review | Planned |
| M26 | Pilot approval and controlled rollout | Planned |
| M27 | v1.0 release decision | Planned |
| M28 | Maintenance and roadmap | Planned |

The [offline adapter SDK and capability registry](docs/adapter-sdk.md) documents M07 mock result contracts. The [fixture workflow and local storage](docs/workflow-storage.md) describes M06's offline SQLite state. The [observation model](docs/observation-model.md) defines the M05 synthetic data contract. The [offline scope policy](docs/scope-policy.md) describes the M04 decision component, not network authorization. See [development instructions](docs/development.md), [contributing](CONTRIBUTING.md), and [security policy](SECURITY.md) for baseline checks. The development-only fixture has a [documented build and verification command](docs/kali-environment.md). There is no operational application installation command or release artifact yet. Installation, usage and configuration instructions will be documented only after their corresponding milestones are implemented and tested.

## Authorized use and reporting

Use ReconBuster only for assets you own or have explicit permission to assess, within the applicable program rules. A discovery, public record, shared IP address, or third-party relationship does not grant testing authorization. Respect request limits and stop conditions. Never commit real assessment reports, raw secret values, session tokens, proxy credentials, or private evidence to a public repository.

Report non-sensitive project bugs or documentation suggestions through the repository's Issues page. Follow the [security policy](SECURITY.md) for private vulnerability reporting; do not publish sensitive assessment evidence in public issues.

## References

- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/)
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/)
- [Kali Linux documentation](https://www.kali.org/docs/)
- [ProjectDiscovery open-source tools](https://projectdiscovery.io/open-source)

## Author & credits

**Maloy Roy Orko — Web Security Insights**

Project owner, creator and original project vision.

- GitHub: [@Maloyroyorko](https://github.com/Maloyroyorko)
- Project: [ReconBuster](https://github.com/Maloyroyorko/ReconBuster)

## License

ReconBuster is licensed under the [MIT License](LICENSE).

Copyright © 2026 Maloy Roy Orko — Web Security Insights.

