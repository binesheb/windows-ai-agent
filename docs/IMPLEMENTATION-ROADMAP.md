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


## Evidence-based reassessment — 2026-12-16

Review scope: fresh default-branch recursive tree at `a8a7274c33a464ab5673d0df93333ff08ee0b3dc` (`truncated=false`); targeted review of `README.md`, `SECURITY.md`, `agent/main.py`, `agent/core/auth.py`, `agent/core/approval.py`, `agent/core/config.py`, `agent/core/paths.py`, `agent/core/policy.py`, `agent/mcp_server.py`, `agent/system/filesystem.py`, `agent/system/processes.py`, `agent/system/services.py`, `agent/audit/logger.py`, `config/agent.yml`, `config/bootstrap.yml`, `requirements.txt`, `.github/workflows/test.yml`, `tools/bootstrap.ps1`, `tools/update.ps1`, and selected tests. This is a targeted static reassessment, not a complete runtime audit. No Windows host, effective ACLs, network exposure, installed dependencies, CI run, or actual bootstrap/update execution was inspected.

### Reconfirmed findings

- **WINAI-SEC-001 — Medium / Medium confidence / OPEN:** `agent/core/auth.py:13-19` writes the API token and attempts `chmod(0o600)`, suppressing failure. This does not establish a Windows owner-only DACL. Actual ACLs remain NOT ASSESSED.
- **WINAI-SEC-002 — Medium / High confidence / OPEN:** `agent/main.py:135-144`, `agent/core/approval.py:18-24,55-73`, and `agent/web/approval.html`: approval decisions use the same bearer token as ordinary API access; caller is represented as the shared `local_token` and the UI does not establish a distinct human approver identity. The current approval manager records decisions only and does not execute operations. Do not treat a token-authenticated decision as independent human authorization for any future executor.
- **WINAI-SEC-003 — Medium / High confidence / OPEN:** `config/agent.yml:8-10`, `agent/core/config.py:17-24`, and filesystem routes in `agent/main.py`: default workspace is `.`, exposing all non-blocked files under the process working directory to holders of the local token. The sensitive-path list is selective and does not demonstrate a general secret-file deny policy. Actual deployment working directory and content are NOT ASSESSED.

### New findings

| ID | Severity | Confidence | Status | Evidence, impact and affected assets | Remediation and testable acceptance | Residual risk |
|---|---|---|---|---|---|---|
| WINAI-SEC-004 | Medium | High | OPEN | `agent/main.py:116-128` accepts an arbitrary `action: dict` in approval creation; `agent/core/approval.py:18-24,33-51` stores that object in an unbounded in-memory dictionary. The inspected API has no per-token request throttling, queue cap, action-size/depth limit, expiry or pruning. A holder of the local API token can submit many large approval objects and exhaust process memory, degrading the local agent. | Set a conservative HTTP request-body limit; validate action schemas per capability and cap serialized size/depth; bound pending/retained queue size; add expiry/pruning and rate limits; return controlled 413/429/503 responses. Tests must show oversized/deep payloads and queue floods are rejected, memory/queue bounds hold, and normal approval lifecycle remains functional. | A compromised same-user process holding the token can still consume local resources within configured limits; OS-level process resource limits remain relevant. CWE-400, CWE-770; NIST SSDF PW.5/PW.8. |
| WINAI-GOV-001 | Medium | High | OPEN | GitHub branch metadata for `main` reports `protected=false` and `protection.enabled=false`. The default branch has no visible branch-protection enforcement. This permits direct updates unless other repository rulesets or controls apply; ruleset coverage was not independently established. | Configure a repository ruleset or branch protection requiring reviewed pull requests, successful CI checks, resolved conversations, and blocking force-push/deletion; define narrowly controlled emergency bypass. Verify effective rules through GitHub API and a non-destructive test PR. | GitHub administration access is required; rulesets, bypass actors and repository-owner exceptions must be reviewed. |

### Positive controls and assurance gaps

- `agent/main.py` requires authentication by default and uses constant-time token comparison; `config/agent.yml` binds the REST service to loopback and disables remote connections as configured. Live binding/reachability remains untested.
- `agent/core/policy.py` denies unknown capabilities and malformed policy structures; default policy keeps write/control operations disabled.
- `agent/mcp_server.py` uses a token verifier and sets loopback host/port; runtime transport behavior was not tested.
- `.github/workflows/test.yml` declares `contents: read`, pins checkout/setup-python to full SHAs, runs PowerShell parsing, `pip check`, and pytest on Windows for Python 3.11–3.13. This workflow was inspected but not executed in this audit.
- `requirements.txt` contains compatible version ranges; no committed lockfile was present in the complete tree. Reproducible dependency installation, SCA, license inventory and SBOM remain NOT ASSESSED.
- No SAST, secret scan, license report, SBOM or provenance attestation was found in the inspected workflow.
- Existing tests cover API basics, policy and approval lifecycle but do not establish Windows DACL isolation, independent human approval, queue/resource bounds, secret-file exclusion or junction/symlink race resistance.
- `tools/update.ps1` checks clean worktree, allowlisted origin and fast-forward-only updates. It fetches `origin/main`; it does not independently verify a signed release manifest. This limitation is already documented in UPDATE.md.

### Updated work register

| ID | Task | Priority | Status | Acceptance evidence |
|---|---|---|---|---|
| WINAI-SEC-001 | Enforce and verify owner-only Windows DACLs for token directory/file | High | OPEN | Windows integration test: current user allowed, second standard user denied; startup fails closed if ACL cannot be applied |
| WINAI-SEC-002 | Require distinct, action-bound human approval before any privileged executor | High | OPEN | Separate verified approver principal; expiry, replay and action-digest tests |
| WINAI-SEC-003 | Narrow default filesystem workspace and deny secret/reparse-point escapes | High | OPEN | Windows tests for root boundary, secret patterns and junction/symlink escapes |
| WINAI-SEC-004 | Bound approval request size, queue growth and request rate | Medium | OPEN | Oversize/flood tests prove deterministic rejection and bounded queue/resource use |
| WINAI-GOV-001 | Protect main with reviewed PRs and required CI checks | Medium | OPEN | Effective GitHub ruleset/branch-protection API evidence and successful test PR |
| WINAI-SUPPLY-001 | Reproducible dependency lock with hashes, SCA, license and SBOM evidence | Medium | NOT ASSESSED | Clean-room locked install plus machine-readable scan/license/SBOM artifacts |
| WINAI-CI-001 | Add appropriate static analysis, secret scanning and build provenance | Medium | NOT ASSESSED | Successful CI reports, least-privilege workflow and verifiable provenance |

### Verification-level decision and release posture

For the local HTTP API, retain OWASP ASVS 5.0.0 Level 2 as a provisional verification target because it exposes workstation inventory, filesystem reads and approval controls. Windows-specific DACL, process isolation, loopback and update-trust controls require native Windows verification beyond ASVS. NIST SP 800-218 v1.1 is the finalized SSDF baseline; Rev. 1 / SSDF 1.2 is still draft. No certification or compliance claim is made.

No source, policy, workflow, dependency, branch-protection setting or runtime configuration was changed in this reassessment. No tests or scans were executed. Findings WINAI-SEC-001 through WINAI-SEC-004 and WINAI-GOV-001 remain OPEN; supply-chain work remains NOT ASSESSED. No item is VERIFIED.


## Targeted reassessment — 2026-12-25

**WINAI-SEC-001** (existing finding and work-register task of the same ID): Medium severity, Medium confidence, OPEN. Automated reviewer, 2026-12-25. Current source evidence: `agent/core/auth.py:12-27`, blob `863b3a271efe39178f9803622b02829a30c31430`: token written before chmod; OSError ignored; existing token read without ACL validation. Affected assets: local API bearer token and control API. Impact: potentially broader local access than intended; actual Windows ACL not assessed. CWE-732; SSDF PW.7/PW.8. Remediation: create directory/file with restrictive Windows DACL before writing secret, validate existing token ACL before use, fail closed on ACL failure. Dependencies: supported Windows host and separate standard test account. Acceptance: authorized account reads token, second account denied, insecure existing ACL and ACL setup failure prevent token use. Verification evidence: static source retrieval only; no runtime tests. Residual risk: same-user malware and privileged administrators. Owner unassigned. Other existing findings and tasks not reassessed this cycle; retain recorded implementation statuses. No code changes.


### Lifecycle maintenance — 2026-12-25

| ID | Severity | Status | Evidence, remediation and acceptance |
|---|---|---|---|
| WINAI-OPS-UPD-001 | High | FIXED—UNVERIFIED | `tools/update.ps1` previously ignored native Git failures and accepted other branches/ahead state; bootstrap ignored pip upgrade failure. Check native exits, require trusted main and clean tree, reject ahead/diverged, merge exact fetched revision and verify HEAD. Acceptance: exact Windows CI parser/tests; synthetic failing git and pip; live service restart not tested. |

Source-level review; no production host changes or real-data operations. Reviewer: automated maintenance; Windows lifecycle qualification remains open until objective runtime evidence.

Exact lifecycle code `eba440eb0cbf65247079bfebcbb0d3ff2b46fe9b`: [CI #319](https://github.com/binesheb/windows-ai-agent/actions/runs/51782357547) success. All three Windows Python matrix jobs passed dependency consistency, PowerShell AST and pytest; updater/bootstrap native failure paths were not executed, so lifecycle status remains FIXED—UNVERIFIED.

## Read-only filesystem reliability repair — 2026-12-28

WINAI-FS-001: MCP `list_directory` shadowed the imported shared helper, causing recursive dispatch rather than invoking the read-only filesystem implementation. Use an explicit import alias. WINAI-FS-002: the shared file read first checked path stat and then called unbounded `read_bytes()`; concurrent growth could exceed the configured limit. Verify opened regular-file metadata, read at most limit+1 bytes, reject overflow, and report actual bytes returned. No new capability, permission, policy, remote exposure or write operation is introduced.

Acceptance: directory tool returns expected metadata through its helper; exact-limit, oversized, concurrent-growth and nonpositive-limit tests pass. Native Windows matrix required before acceptance. These focused fixes do not close WINAI-SEC-003 (workspace scope, secret/reparse protection) or the other security/approval findings. Full path replacement races and Windows ACL controls remain unverified. Existing larger privileged-feature draft PRs #10 and #12 are not merged or activated by this repair.

## WINAI-SEC-003A — non-dereferencing directory metadata (2027-01-01)

Exact source `d36d5c0744d574e38c9488153ca1d5e9a2a9ef74` uses a single entry `lstat`, excludes symlinks, Windows reparse-attribute entries and special file types, and returns the same names, local paths, type and size for ordinary files/directories. It no longer invokes target-following `stat`, `is_dir` or `is_file` on listing entries. The existing sorted-result limit, REST/MCP callers, configured workspace and read capability are unchanged. This is defense in depth, not a complete filesystem security boundary.

[Windows CI 53052838303](https://github.com/binesheb/windows-ai-agent/actions/runs/53052838303) passed Python 3.11, 3.12 and 3.13, each 28 tests passed (including actual disposable outside-target symlink omission, synthetic Windows reparse metadata/no dereference, regular sorted metadata/limit) with three warnings. Dependency consistency and PowerShell parser validation passed. WINAI-SEC-003 remains partial: true Windows junction and other reparse-point types, parent traversal/race-resistant handle authorization, secret-name exclusions and dedicated workspace policy remain separate gates. No operator device, token, arbitrary command or production deployment was accessed. Existing remote-execution and job PRs remain unchanged.
