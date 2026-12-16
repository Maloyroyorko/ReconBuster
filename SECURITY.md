# Security policy

ReconBuster is maintained by **Maloy Roy Orko — Web Security Insights** under the [MIT License](LICENSE). It is in development and currently has no supported software releases or live reconnaissance engine.

## Reporting a vulnerability in ReconBuster itself

Use GitHub's private vulnerability reporting feature if available on this repository. If it is not enabled, contact [the maintainer](https://github.com/Maloyroyorko) to arrange a private disclosure channel before sending details. Do not include sensitive details in a public issue.

Provide a concise description, affected commit, impact, minimal synthetic reproduction, and suggested remediation if available. Remove real credentials, personal information, customer data and target identifiers. Coordinate disclosure with the maintainer; no fixed response or bounty is promised.

## Authorized testing and evidence

- Use only your own systems, synthetic fixtures or assets explicitly authorized under applicable assessment rules.
- Discovery does not authorize access. Respect exclusions, rate limits and stop conditions.
- Do not exploit, claim resources, validate exposed credentials, bypass protective infrastructure, or automate submissions.
- Do not commit keys, proxy credentials, tokens, private evidence, real assessment outputs or logs. Ignore rules are a convenience, not a security boundary. Review staged changes before pushing.
- If a real secret is accidentally committed, stop publication, notify its owner, revoke or rotate it, and coordinate removal; deleting the working copy alone does not remove Git history.

Development CI runs only offline tests; it must not invoke live reconnaissance or use provider credentials. See [the charter](docs/charter.md).
