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


## Evidence-based reassessment — 2026-12-15

Review scope: re-fetched the current default-branch tree and inspected `agent/core/auth.py`, `agent/core/config.py`, `agent/core/paths.py`, `agent/core/policy.py`, `agent/core/approval.py`, `agent/main.py`, `agent/mcp_server.py`, `agent/system/filesystem.py`, `agent/audit/logger.py`, `config/agent.yml`, `policies/default.yml`, `agent/web/approval.html`, `tests/test_api.py`, `tests/test_approval.py`, `tests/test_filesystem_policy.py`, `tests/test_policy_safety.py`, `.github/workflows/test.yml`, `requirements.txt`, `SECURITY.md`, `docs/ARCHITECTURE.md`, `UPDATE.md` and `tools/binesh-bootstrap.ps1`. This is a targeted static review; no Windows runtime, ACL inspection, test execution, dependency scan, secret scan or network exposure test was performed.

### Rechecked finding

- **WINAI-SEC-001 — Medium / Medium confidence / OPEN:** `agent/core/auth.py` creates the token file under LocalAppData, then attempts `Path.chmod(0o600)` and suppresses `OSError`. This does not establish a restrictive Windows DACL. The actual effective ACL is still NOT ASSESSED. Remediation remains explicit owner-only DACL creation and verification, with startup/token creation failing closed if the ACL cannot be applied. Acceptance: Windows integration evidence shows the current user can read the token and a separate standard local user cannot. Residual risk: same-user malware and local administrators remain in scope for separate threat treatment.

### Additional findings

| ID | Severity | Confidence | Status | Evidence / impact | Remediation and testable acceptance | Residual risk |
|---|---|---|---|---|---|---|
| WINAI-SEC-002 | Medium | High | OPEN | `agent/main.py:135-144` protects approval decisions with the same `require_authentication` dependency used for ordinary API access. `agent/core/approval.py:18-24, 55-73` records the caller as the shared `local_token` identity and defaults `decided_by` to `local_user`. The approval UI uses that same token for both listing and deciding. The current approval component records decisions only and does not execute operations, so no direct privileged execution impact is established today. If future executors treat this decision as human authorization, any process possessing the shared agent token can approve its own pending request; the recorded approver identity is not independently authenticated. Candidate mapping: CWE-863 (Incorrect Authorization), NIST SSDF PW.4/PW.8. | Separate requester and approver trust: require a distinct interactive OS-user confirmation or separately protected approval credential/step-up flow; bind approval to immutable action digest, requester, expiry and one-time decision; never equate bearer-token possession with human approval. Add API tests proving the requester credential cannot approve, replay/expired decisions fail, and decision identity is derived from a verified principal. | Same-user malware may still control an interactive local session; no operation executor is currently present in the reviewed approval component. |
| WINAI-SEC-003 | Medium | High | OPEN | `config/agent.yml:8-10` configures filesystem workspace path `.` with read access. `agent/core/config.py:17-24` accepts that workspace, and `agent/main.py:190-207` exposes authenticated directory listing and file reads inside allowed roots. The path policy blocks selected Windows/system and credential directories but does not show a general sensitive-filename policy for repository-local files such as `.env`, local configuration overrides, reports or logs. If the agent is launched from the repository root, its authorized read boundary includes that root. This may disclose local secrets or operational data to any holder of the local agent token. | Replace the broad default with a dedicated, explicitly provisioned data workspace; document the working-directory dependency; deny sensitive filename patterns and secret-bearing files as defense in depth; avoid reading symlink/reparse targets outside the approved root. Add Windows tests proving repository-root files and secret-pattern files are denied unless explicitly allowlisted, including junction/symlink escape cases. | A deliberately allowlisted file can still contain sensitive data; local administrator and same-user compromise remain relevant. |

### Positive controls reconfirmed

- `agent/main.py:48-59` requires a token by default and uses `hmac.compare_digest`; `config/agent.yml` does not override the separate `agent.require_authentication` key, so the code default remains required.
- `policies/default.yml` keeps write/control capabilities disabled; `agent/core/policy.py` denies unknown capabilities and malformed policy structures.
- `agent/mcp_server.py` uses a token verifier and binds the MCP server to loopback in its settings.
- `.github/workflows/test.yml` has workflow-level `contents: read`, SHA-pinned checkout/setup-python actions, Windows PowerShell parsing, `pip check` and pytest execution steps. Workflow configuration is evidence of intended checks, not evidence that the checks passed in this audit.
- `tools/update.ps1` checks for a clean worktree, restricts origin URLs and uses fast-forward-only updates. It still trusts fetched `origin/main`; the update guide correctly says production automation should move to signed, versioned release artifacts.

### Quality and assurance gaps

- `requirements.txt` uses compatible version ranges rather than exact hashes/locked transitive dependencies; no committed lock file was present in the inspected tree. Reproducibility and dependency/SCA status remain NOT ASSESSED.
- CI installs dependencies and runs `pip check`, PowerShell parser validation and pytest; no configured SAST, secret scan, license report, SBOM or provenance attestation was found in the inspected workflow.
- Existing tests cover basic API, policy and approval lifecycle behavior, but do not evidence Windows DACL isolation, distinct human approver identity, token ACL failure handling, secret-file exclusion or symlink/junction race resistance.
- The unauthenticated `/health`, `/auth/status` and static approval UI routes were observed. Their current responses/UI do not establish a credential leak or remote exposure; network binding and live reachability were not tested.
- No arbitrary command execution or write executor was found in the reviewed modules; this does not prove every future module is safe.

### Work register additions

| ID | Task | Priority | Status | Acceptance evidence |
|---|---|---|---|---|
| WINAI-SEC-002 | Establish independent, action-bound human approval identity before any privileged executor is added | High | OPEN | Negative API tests; distinct approver principal; replay/expiry/action-binding tests |
| WINAI-SEC-003 | Narrow default filesystem workspace and enforce secret/reparse-point protections | High | OPEN | Windows integration tests for root boundary, secret patterns and junction/symlink escape |
| WINAI-SUPPLY-001 | Add a committed reproducible dependency lock with hashes and SCA/license/SBOM evidence | Medium | NOT ASSESSED | Clean-room install from lock; scan reports and license inventory |
| WINAI-CI-001 | Add appropriate static analysis, secret scanning and build provenance controls | Medium | NOT ASSESSED | Successful CI reports; least-privilege workflow and provenance verification |

### Verification-level decision

For the local HTTP API, use OWASP ASVS 5.0.0 Level 2 as the minimum verification target because the API exposes workstation inventory and approval-control surfaces. Apply additional risk-driven verification to any future process/service/write executor; Level 2 selection is a target, not evidence of achieved verification. Windows-specific controls (DACLs, loopback binding, process isolation, update trust) require platform tests beyond ASVS.

### Review outcome

No source, policy, workflow, dependency or runtime configuration was changed. No tests or scans were executed. Existing finding WINAI-SEC-001 remains OPEN; new findings WINAI-SEC-002 and WINAI-SEC-003 are OPEN. No item is VERIFIED. This document update is a governance record only.
