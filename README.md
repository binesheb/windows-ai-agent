# BNSh Windows AI Agent

A security-first local control plane for AI-assisted development and administration on a Windows workstation.

## Current capabilities

- Authenticated REST API and MCP server, both loopback-only.
- ChatGPT Desktop local stdio plugin and personal marketplace registration (desktop local threads only).
- System, process, service and workspace inspection.
- Policy-controlled file writes in explicitly write-enabled workspaces.
- Local Git status, diff, log, branch, add and commit operations.
- Exact-action, expiring, single-use approval records.
- Approval-gated PowerShell execution with bounded script size, timeout and output.
- Asynchronous build/test jobs up to 30 minutes, two concurrent jobs, bounded output, status retrieval and cancellation.
- Windows installation, update, stop, reset and uninstall scripts.

## Security boundaries

- File writes, Git and PowerShell are disabled by default.
- PowerShell is **not a sandbox**. If enabled and approved, it runs with the Windows account's permissions.
- A working directory is not a security boundary.
- Approval and job state are currently in-memory and are lost on restart.
- The local Approval Center uses the same local agent token; a separate Windows broker identity is still required.
- Do not expose the REST/MCP ports to the network. Secure remote pairing and a relay are not implemented.

## Install on Windows

See [Windows installation and operation](docs/INSTALLATION.md). PR #10 is still a draft; use the fix/mcp-directory-listing branch until it is merged.

Quick start from a clone:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\tools\install.ps1
```

The installer uses a Limited-privilege logon task and does not require administrator elevation. It requires Git for Windows and Python 3.11–3.13 to be installed.

## Local development

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn agent.main:app --host 127.0.0.1 --port 8765
```

Run the MCP bridge in a second terminal:

```powershell
python -m agent.mcp_server
```

## Repository structure

```text
agent/          REST API, MCP bridge, policy, approvals, jobs and system tools
config/         Runtime configuration
policies/       Deny-by-default capability policy
docs/           Architecture, security and installation guides
tools/          Windows install/update/stop/reset/uninstall scripts
tests/          Automated tests
.github/        CI automation
```

## Validation

The latest verified Windows CI matrix (#307) passed 82 tests on each of Python 3.11, 3.12 and 3.13 (246 successful test executions). PowerShell script parsing and dependency checks passed on all three jobs. The Python 3.11 job also smoke-tested installation, personal ChatGPT plugin registration, scheduled-task startup, REST health, MCP listener readiness, token reset, and uninstall/purge.

The installer has passed syntax validation in CI but has not yet been executed on the user's physical Windows PC. Device acceptance testing remains required.

## Roadmap

- [x] Authenticated loopback REST and MCP APIs
- [x] Deny-by-default capability policy and audit logging
- [x] Filesystem read/write with workspace boundaries
- [x] Exact-action approval expiry and single-use enforcement
- [x] Approval-gated PowerShell runner
- [x] Asynchronous build/test jobs and cancellation
- [x] Workspace-scoped local Git operations
- [x] Windows install/update/stop/reset/uninstall scripts
- [ ] Durable approvals and job history
- [ ] Separate Windows approval broker identity
- [ ] Device installation and acceptance test
- [ ] Secure remote pairing/relay
- [ ] GUI automation and screenshots
- [ ] Docker operations

See [SECURITY.md](SECURITY.md) before enabling any write or execution capability.
