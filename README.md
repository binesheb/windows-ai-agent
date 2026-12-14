# Windows AI Agent

Security-first local control plane for AI-assisted interaction with a Windows computer.

## Vision

Give an AI useful access to a Windows machine without turning the computer into an unrestricted remote shell.

```text
AI / Codex
    |
    v
Windows AI Agent
    |
    +-- Authentication
    +-- Policy Engine
    +-- Capability Registry
    +-- Approval Manager
    +-- Audit Log
    |
    +-- System
    +-- Files
    +-- Processes
    +-- Services
    +-- PowerShell
    +-- Git
    +-- Docker
```

## Security principles

1. Localhost-only by default.
2. Read-only by default.
3. Every operation maps to a named capability.
4. Unknown capabilities are denied.
5. Sensitive operations require approval.
6. Dangerous operations require explicit confirmation and additional safeguards.
7. Secrets never belong in Git.
8. Security-relevant actions are audited.
9. A local kill switch will be available before privileged features are enabled.
10. GitHub is the source of truth for code and policy, not a credential store.

## Current release

**v0.5.1 — Foundation and controlled filesystem access**

The current baseline provides a localhost API, system and process/service inventory, authenticated protected endpoints, deny-by-default capability policy, approval primitives, audit logging, controlled filesystem read access, automated tests, and CI. It intentionally provides no arbitrary command execution.

## Binesh AI bootstrap

The repository now includes a setup agent for preparing a Windows machine for local Binesh AI development.

Run from a clone of this repository:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\tools\binesh-bootstrap.ps1
```

The bootstrap detects hardware, installs/verifies Ollama, chooses a conservative local model, pulls it, runs a real inference test, prepares the Python environment, validates the agent source, and writes `agent-report.json`.

Override the model when desired:

```powershell
.\tools\binesh-bootstrap.ps1 -Model qwen3:8b
```

See [docs/binesh-bootstrap.md](docs/binesh-bootstrap.md) and [docs/architecture-bootstrap.md](docs/architecture-bootstrap.md).

## Development

Python 3.11+ is recommended.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn agent.main:app --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765/docs` for the local API documentation.

## Repository structure

```text
agent/
  api/          API routes
  audit/        security audit logging
  core/         policy/capability core
  system/       Windows/system inspection
config/         runtime configuration
policies/       capability policy
docs/           architecture and security documentation
tools/          bootstrap, update and test scripts
tests/          automated tests
.github/        CI automation
```

## Roadmap

- [x] Secure repository foundation
- [x] Local read-only API
- [x] System inventory
- [x] Deny-by-default policy engine
- [x] Audit logging
- [x] Automated tests and CI
- [x] Capability registry
- [x] Authentication
- [x] Approval workflow
- [x] Filesystem read capability
- [x] Process inspection
- [x] Windows service inspection
- [x] Binesh AI bootstrap and machine report
- [ ] Controlled process/service operations
- [x] Approval-gated PowerShell execution (not a sandbox)
- [x] Workspace-scoped Git integration (local operations only)
- [ ] Docker integration
- [ ] Windows service installer
- [ ] Secure outbound remote-control channel
- [ ] Desktop approval UI
- [ ] Multi-machine management
- [ ] Signed controller/agent feedback channel

## Contribution

Ideas, issues, security reviews, pull requests, and forks are welcome. Security-sensitive changes should be reviewed carefully before merging.

See `SECURITY.md` and `CONTRIBUTING.md`.


## Approval-gated PowerShell execution

The current MCP bridge can request a PowerShell approval, check its status, and execute the exact script only after the local user approves it in the Approval Center. The bridge has no approve/deny tool. PowerShell remains disabled by default in `policies/default.yml`; an administrator must explicitly enable it before the workflow can be used.

See [the MCP bridge guide](docs/mcp-bridge.md) for setup, security limits, and the remaining remote-connection work.


## Long-running build and test jobs

The agent now supports approved asynchronous PowerShell jobs up to 30 minutes, with a two-job concurrency limit, bounded output, status polling and cancellation. Jobs must run in an explicitly write-enabled workspace. The job registry is in-memory and is not yet durable across restarts. See [docs/mcp-bridge.md](docs/mcp-bridge.md).


The agent also supports approved asynchronous build/test jobs (up to 30 minutes) with cancellation, bounded logs and a two-job concurrency limit. The job registry is currently in-memory. PowerShell is not a sandbox and runs with the Windows user's permissions; keep the API and MCP listeners loopback-only.
