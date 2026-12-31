# Phase 4 verification · 29 December 2026

| Check | Local result |
|---|---|
| Locked runtime and test packages | Installed together in an isolated Python 3.12 environment with hashes enforced |
| Security regression | Passed. Origin validation, host restrictions, private files, session cookie attributes, stored credentials, viewer permissions, logout and rate limit |
| API and browser | Passed. Historical dashboard, SOC replay, incident actions, reports, role changes and responsive layout. Browser tests used local headless Chromium |
| pip-audit 2.10.1 | No known vulnerabilities reported for the three pinned Python dependency lists at check time |
| Bandit 1.9.4 | No unsuppressed medium or high findings. The container's internal bind has a scoped B104 exception |
| Compose v2.39.4 | Config validation and policy assertions passed, including loopback-only host port |
| Hadolint and actionlint | Dockerfile and workflow static checks passed |
| Docker image, volume restart and GitHub Actions | Pending an engine and repository runner. Neither a container build nor a registry push was executed locally |
| Windows launcher | Included, not executed on Windows |

This record covers a synthetic local prototype. Dependency advisories may change. No third-party systems were tested. See README.md for reproducible commands, deployment scope and the release workflow.
