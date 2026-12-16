# Contributing to ReconBuster

Project owner: **Maloy Roy Orko — Web Security Insights**.

1. Read the [charter](docs/charter.md), [milestone ledger](docs/milestones.md), and [security policy](SECURITY.md).
2. Discuss work in a GitHub issue and identify the authorized milestone. Do not start the next milestone until the owner explicitly opens it.
3. Use a focused branch and pull request for ordinary contributions. Keep changes within the current milestone and preserve attribution.
4. Write deterministic tests using synthetic fixtures only. Run the documented [baseline smoke checks](docs/development.md) before submitting. Do not run real-target reconnaissance, install future milestone tooling or include credentials in CI.
5. Review the diff for secrets, outputs, unsupported claims, license obligations and scope changes. Include test results and any limitations in the pull request.

Contributions to this repository are offered under its [MIT License](LICENSE); third-party dependencies, data and assets must retain their own applicable licenses. Discuss security-sensitive defects privately as described in SECURITY.md.
