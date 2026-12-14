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


## BNSh Windows development-agent milestone (2026-12-14)

This status section records repository changes only; it does not claim installation or access to a user's physical Windows PC.

| Work item | Current state | Evidence / limitation |
|---|---|---|
| MCP directory-listing collision | VERIFIED—CI #299 | Helper renamed and isolated for testing; PR #10 draft. |
| Approval lifecycle | VERIFIED—CI #299 | Five-minute default expiry, canonical action SHA-256 binding, capability binding, atomic single-use consume; in-memory only. |
| PowerShell runner | VERIFIED—CI #299 | Script via stdin, shell disabled, 64 KiB script cap, 1–120 second timeout, output capture capped at 1 MiB per stream, process-tree termination. |
| PowerShell REST route | VERIFIED—CI #299 | Authenticated; exact approval is consumed before execution; disabled by default. |
| PowerShell MCP workflow | VERIFIED—CI #299 | Request approval, inspect status, execute approved action; no approve/deny MCP tool. |
| Workspace file writes | VERIFIED—CI #299 | Requires filesystem_write policy and an explicit access: write workspace; atomic replacement and byte limit. |
| Git operations | VERIFIED—CI #299 | status, diff, log, branch, add, commit; restricted to write workspaces; no push/pull/fetch. |
| Windows lifecycle scripts | VERIFIED—CI #299 | Install/update/stop/reset/uninstall scripts, Limited-privilege scheduled task, health checks and log rotation pass PowerShell syntax validation; physical-device install remains untested. |
| MCP resource binding | VERIFIED—CI #299 | Access token is bound to exact Streamable HTTP resource URL /mcp. |
| ChatGPT Desktop local plugin | VERIFIED—CI #299 | Personal marketplace registration, stdio MCP initialize/tool discovery, and Windows install/uninstall smoke test pass. Actual ChatGPT Desktop UI installation and local-thread use remain untested. | 
| Windows PC installation and end-to-end use | NOT VERIFIED | No connected local device session is available in this workstream. |
| ChatGPT Desktop local connection | VERIFIED—CI #299 | Local stdio plugin runs on the same Windows PC; no public relay or inbound tunnel required. Desktop UI acceptance remains outstanding. |
| Remote ChatGPT web/mobile connection | NOT IMPLEMENTED | Local stdio plugins are desktop-only; no remote relay is implemented or required for the Desktop path. |
| GUI automation and screenshots | NOT IMPLEMENTED | Not yet exposed. |
| Build/test orchestration | VERIFIED—CI #299 | Async approved PowerShell jobs up to 30 minutes, two concurrent jobs, 50 in-memory records, bounded output, status retrieval and cancellation. Job history is not durable. |

### Validation record

- Windows Actions run #168 completed successfully on the earlier implementation head: all three Windows jobs passed on Python 3.11, 3.12, and 3.13, with 62 tests passing per version (186 successful test executions).
- Dependency verification and PowerShell script syntax validation passed on all three jobs. One non-blocking Starlette/httpx deprecation warning remains.
- Windows Actions run #246 completed successfully on Python 3.11, 3.12, and 3.13. Each job passed 75 tests (225 successful test executions across the matrix).
- The run includes the asynchronous job manager, API/MCP job tools, installer/update/stop/reset/uninstall scripts, linked-worktree metadata checks, and exact MCP /mcp resource binding.
- The Python 3.11 job also executed the install lifecycle smoke test successfully: scheduled task/token creation, token reset, and uninstall/purge cleanup.
- The lifecycle smoke test passed again on run #256 after the updater became branch-aware.
- Run #263 extended that smoke test to start both agent processes, verify REST health and the MCP listener, and verify both ports were closed after uninstall/purge.
- Windows Actions run #299 passed 82 tests on each Python version (246 total), including local stdio MCP initialize/tool discovery and plugin manifest/marketplace tests.
- The Python 3.11 lifecycle smoke test also verified personal marketplace registration, plugin folder installation/removal, scheduled-task startup, REST health, MCP port readiness, token reset, and both listeners stopping after uninstall.
- Dependency verification and PowerShell script syntax validation passed on all three jobs. One non-blocking Starlette/httpx deprecation warning remains.
- The current repository head is **CI-verified on GitHub-hosted Windows runners**, but no implementation has been installed or end-to-end tested on the user's Windows PC.
- No claim is made that PowerShell has executed successfully on the user's PC.
- The default policy remains read-only: filesystem_write, git, and powershell are disabled.

### Remaining gates before the requested milestone

1. Add durable job history, streaming logs, restart recovery and build/test templates for .NET, Python and Node.js.
2. Install and acceptance-test on the actual Windows PC, including ChatGPT Desktop plugin installation, local-thread tool calls, scheduled-task restart, and uninstall/purge behavior.
3. Separate local human approval from the agent credential with a dedicated Windows broker identity as a security hardening step.
4. Verify an end-to-end cycle on the Windows PC: create project, edit files, run Git, build, run tests, collect failures, patch, and rerun.
5. GUI automation and screenshots remain a later stage; remote web/mobile access is not part of the local Desktop milestone.

