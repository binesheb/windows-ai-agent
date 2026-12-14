# windows-ai-agent — Implementation Roadmap

**Canonical implementation roadmap** · 2026-12-14 · **NOT ASSESSED**

Repository: `binesheb/windows-ai-agent`. Establish actual product scope, lifecycle, user groups, platforms, integrations, data classification and constraints from repository evidence; leave unknowns unassessed.

## Standards baseline

- Secure SDLC: [NIST SSDF SP 800-218 v1.1](https://csrc.nist.gov/pubs/sp/800/218/final).
- Web/API controls where applicable: [OWASP ASVS 5.0.0](https://asvs.owasp.org/), [OWASP Top 10](https://owasp.org/www-project-top-ten/) and [Cheat Sheets](https://cheatsheetseries.owasp.org/); choose verification level by risk.
- Weakness classification: [CWE](https://cwe.mitre.org/).
- Supply-chain security: [SLSA v1.2](https://slsa.dev/spec/v1.2/) and [OpenSSF Scorecard](https://scorecard.dev/).
- OS/container/network/device hardening: applicable [CIS Benchmarks](https://www.cisecurity.org/cis-benchmarks) and vendor guidance.
- Tailor to desktop, mobile, embedded, network, library, data or documentation scope; no compliance certification is implied.

## Requirements and design traceability

- [ ] Identify authoritative PRD; record PRD NOT PRESENT if absent and whether required.
- [ ] Trace requirements to code/configuration, tests and acceptance evidence.
- [ ] Resolve stale or contradictory documentation; keep one authoritative source per topic.
- [ ] Document architecture, interfaces, data flows, trust boundaries, threat model and ADRs.
- [ ] Link related project, security, release and operations documents.

## Phased delivery

| Phase | Deliverable / gate | Status |
|---|---|---|
| P0 Discovery | Repo/PRD/source/test/dependency/CI/deployment/doc inventory | NOT ASSESSED |
| P1 Design | Architecture, threat model, data flow, ADRs, acceptance criteria | NOT ASSESSED |
| P2 Foundation | Reproducible build, config/secrets, CI and test harness | NOT ASSESSED |
| P3 Implementation | Traceable features and acceptance tests | NOT ASSESSED |
| P4 Assurance | Security, dependency, static, integration, resilience/recovery tests | NOT ASSESSED |
| P5 Release | Version, notes, SBOM, provenance/signing where feasible, deploy/rollback | NOT ASSESSED |
| P6 Operations | Monitoring, backups/restore, support and vulnerability response | NOT ASSESSED |

## Security and privacy

- [ ] Threat model assets, attack surface, trust boundaries and abuse cases.
- [ ] Review authentication, authorization, least privilege and isolation where applicable.
- [ ] Validate input/output, injection, file processing and abuse/rate controls.
- [ ] Scan secrets and protect credentials across source, logs, images, CI and artifacts.
- [ ] Review encryption, key/certificate lifecycle, data minimization, retention, deletion and audit logs.
- [ ] Review dependencies, provenance, licenses, patch policy, CI permissions, branch protection and workflow pinning.
- [ ] Review host/container/network exposure, service accounts, filesystem permissions and backup/recovery.
- [ ] For firmware/devices: enrollment, debug interfaces, secure boot, signed OTA and anti-rollback as applicable.
- [ ] Findings need stable ID, severity, confidence, exact path/line, evidence, impact, control mapping, fix, verification and residual risk.

## Quality and production gates

- [ ] Unit, integration, end-to-end and negative/authorization tests as applicable.
- [ ] Static analysis, lint/type checks, SCA, license and secret scans.
- [ ] IaC/container/device/configuration scans where relevant.
- [ ] SBOM and artifact integrity/provenance; signing where supported.
- [ ] Compatibility, performance, accessibility and resilience checks as relevant.
- [ ] Migration, backup/restore, rollback and DR rehearsal for stateful systems.
- [ ] Release requires CI evidence and no unresolved release-blocking findings.

## Deployment, operations and docs

Document install/configuration, prerequisites, ports/network flows, secret provisioning, persistence, migrations, health checks, logs/metrics/alerts, backup/restore, upgrades, rollback, support and EOL. Maintain authoritative PRD, architecture/ADR, SECURITY, testing, installation, operations/recovery and troubleshooting docs as needed; cross-link and avoid duplicate instructions.

## Task register

Statuses: **NOT ASSESSED, OPEN, PLANNED, IN PROGRESS, BLOCKED, FIXED—UNVERIFIED, VERIFIED, ACCEPTED RISK**. VERIFIED only with implemented fix, test/evidence, reviewer and date. Accepted risk requires rationale, approver and review date.

| ID | Task | Priority | Status | Acceptance evidence |
|---|---|---|---|---|
| ENG-001 | Complete repo and requirements baseline | High | NOT ASSESSED | Inventory and traceability |
| SEC-001 | Threat model and security assessment | High | NOT ASSESSED | Threat model and mapped tests |
| QA-001 | Automated quality/security gates | High | NOT ASSESSED | CI reports |
| OPS-001 | Deployment/rollback/recovery validation | High | NOT ASSESSED | Rehearsal or justified N/A |

Each finding records confidence, path/line, evidence, impact, standard mapping, remediation, verification, dependency, known owner and residual risk.

## Change control

Safe documentation changes may proceed. Production, credentials, personal data, network exposure, firmware, destructive migrations and persistent storage changes require explicit approval, backup, change plan and rollback. Never claim unverified fixes. Review every audit cycle and preserve history.

## Review log

| Date | Result |
|---|---|
| 2026-12-14 | Standard roadmap created; project-specific state NOT ASSESSED pending evidence-based review |


## Evidence-based source review — 2026-12-14

Review scope: default-branch agent/main.py, agent/core/auth.py, agent/core/config.py, agent/core/policy.py, agent/core/paths.py, agent/system/filesystem.py, config/agent.yml, SECURITY.md and README. This is a targeted static review, not a full codebase audit. No Windows host runtime, local ACL, network exposure, dependency scan, secret scan or CI execution was performed in this review.

### Confirmed positive controls (source evidence only)

- agent/main.py: authentication is required by default when agent.require_authentication is absent; X-Agent-Token comparison uses hmac.compare_digest.
- agent/core/policy.py: unknown capabilities, missing policy, malformed YAML and invalid capability entries fail closed; sensitive/dangerous actions require approval.
- agent/core/paths.py: canonicalizes paths, checks configured roots and blocks listed sensitive Windows/user locations.
- config/agent.yml: binds to 127.0.0.1, disables remote connections, and configures a read-only workspace. These are configuration intentions; live host binding was not tested.
- agent/system/filesystem.py: file reads are bounded and directory listing returns metadata only.

### Finding register

| ID | Severity | Confidence | Status | Evidence and impact | Remediation / verification | Residual risk |
|---|---|---|---|---|---|---|
| WINAI-SEC-001 | Medium | Medium | OPEN | agent/core/auth.py writes the token under the current user's LocalAppData and calls Path.chmod(0o600), suppressing OSError. On Windows, POSIX mode bits do not establish a Windows DACL equivalent to owner-only access. If inherited directory/file ACLs are broader than intended, another local account or process may read the agent token and authenticate to the local control API. Actual ACLs were not inspected. | Create the token directory and file with an explicit Windows security descriptor/DACL granting access only to the current user and required system principals; fail closed if ACL application/verification fails. Add Windows integration tests that inspect effective ACLs and prove a second local user cannot read the token. Record OS build, test identity and ACL evidence. | Local administrator/SYSTEM access remains outside ordinary user-level isolation; local malware executing as the same user can still access the token. |

### Work register updates

| ID | Task | Priority | Status | Acceptance evidence |
|---|---|---|---|---|
| WINAI-SEC-001 | Enforce and verify owner-only Windows ACLs for the local API token directory and file | High | OPEN | Windows integration test proves current-user access and denies a second local user; failure to apply ACL blocks startup/token creation |
| WINAI-QA-001 | Verify local-only binding, authentication-required behavior, deny-by-default policy, path traversal/symlink handling and approval replay resistance on supported Windows versions | High | NOT ASSESSED | Repeatable Windows test report and host configuration evidence |

### Review limitations and release posture

- The configured read-only workspace is the current directory in config/agent.yml; this is broader than a dedicated data workspace and should be treated as deliberate repository/workspace exposure, not silently changed. Confirm the installed host's working directory contains no secrets before enabling filesystem read access.
- No arbitrary command execution capability was found in the reviewed agent/main.py excerpt; this does not establish that all modules are free of execution primitives.
- No code or runtime configuration was changed. No tests were run. Findings remain OPEN or NOT ASSESSED; no control is marked VERIFIED.
- Relevant mapping: NIST SSDF PW.4/PW.7/PW.8 and RV.1; CWE-732 (Incorrect Permission Assignment) as a candidate weakness classification; Windows access-control and least-privilege guidance. OWASP ASVS is applicable only to the local HTTP API controls and should be selected proportionately; this is not a conventional public web application.
