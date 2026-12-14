# ChatGPT / MCP Bridge

The Windows AI Agent exposes a separate Model Context Protocol (MCP) bridge for AI clients.

## Security model

- The MCP bridge listens on `127.0.0.1:8766` only.
- The REST API listens on `127.0.0.1:8765` only.
- MCP clients authenticate with the local agent Bearer token.
- The policy engine is authoritative; PowerShell is disabled by default.
- MCP can request a PowerShell approval and check its status.
- MCP can submit an execution request only after a local user approves the exact command, timeout and output limit in the Approval Center.
- There is deliberately no MCP tool to approve or deny an operation.
- Approvals expire after five minutes by default, are bound to a canonical SHA-256 digest of the action, and can be consumed once.
- Direct PowerShell requests are limited to 120 seconds. Approved asynchronous build/test jobs support up to 1800 seconds, at most two concurrent jobs, a 50-record in-memory queue, cancellation, a 64 KiB script limit, and a maximum 1 MiB output capture per stream.
- Workspace-scoped filesystem writes are exposed through `write_file`, but remain disabled by default and require an explicit `access: write` workspace plus the `filesystem_write` policy capability. Process control, service control, Docker, and network-control tools are not exposed yet. Git is limited to `status`, `diff`, `log`, `branch`, `add`, and `commit` inside write-enabled workspaces; remote Git operations are not exposed.

The approval queue and job registry are currently in memory. Restarting the agent invalidates pending approvals and loses job history. This is fail-closed for approvals, but durable job history and recovery are still future work.

**Important execution boundary:** PowerShell is not a sandbox. It runs with the permissions of the Windows account running the agent. A job working directory sets the starting directory; it does not restrict filesystem or network access. The Approval Center uses the same local agent token, so this is not a separate Windows security identity. Keep both listeners loopback-only; a separate Windows broker/service identity is required before remote control.

## Start the REST API and MCP bridge

From the repository root:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn agent.main:app --host 127.0.0.1 --port 8765
```

In a second terminal:

```powershell
.\.venv\Scripts\Activate.ps1
python -m agent.mcp_server
```

The MCP endpoint is:

`http://127.0.0.1:8766/mcp`

## Available MCP tools

Read-only:
- `get_system`
- `list_processes`
- `list_services`
- `list_workspaces`
- `list_directory`
- `read_file`
- `write_file` (disabled unless policy and a write-enabled workspace are configured)
- `git_operation` (disabled unless the Git capability and a write-enabled workspace are configured)
- `get_capabilities`

Approval-gated PowerShell (available only when policy enables the capability):
- `request_powershell_approval`
- `get_powershell_approval_status`
- `execute_approved_powershell`
- `request_build_job_approval`
- `start_approved_build_job`
- `get_job`
- `list_jobs`
- `cancel_job` (remains available as a safety action)

## PowerShell approval workflow

1. An MCP client calls `request_powershell_approval` with the exact script and execution limits.
2. The local user opens `http://127.0.0.1:8765/approval-ui`, connects using the local token, reviews the script, and selects Approve or Deny.
3. The MCP client checks status with `get_powershell_approval_status`.
4. Only after approval, it calls `execute_approved_powershell` with the same script and limits. Any change to the script or limits invalidates the approval.
5. The approval is consumed atomically before execution. A retry requires a new approval.

The direct execution endpoint is limited to 120 seconds. The asynchronous job API supports up to 1800 seconds, two concurrent jobs, cancellation, and bounded output. Job listings return metadata and 1 KiB output previews; a single job detail returns its full bounded output.

## Long-running build/test jobs

1. Call `request_build_job_approval` with the exact script, working directory, timeout and output limit.
2. The local user reviews and approves the action in the Approval Center.
3. Call `start_approved_build_job` with the same action and approval ID.
4. Poll `get_job` or `list_jobs` for status and bounded output. Call `cancel_job` to request process-tree termination.
5. Jobs run only in an explicitly write-enabled workspace. The registry and results are in memory; a service restart loses job history and stops the agent process. Durable job history and recovery are future work.

## Enabling PowerShell

PowerShell remains disabled in `policies/default.yml`. An administrator must explicitly enable the `powershell` capability with risk `dangerous`, then restart the REST API and MCP processes. Do not expose either local HTTP listener to the network. Do not use a public tunnel until a separately reviewed authenticated relay and device-pairing design is implemented.

## Token

The MCP bridge uses the same token stored locally at:

`%LOCALAPPDATA%\WindowsAIAgent\auth.token`

Never commit or paste the token into GitHub, issues, logs, or chat.

## ChatGPT connectivity

ChatGPT does not directly connect to a localhost MCP server. A supported secure remote MCP tunnel or private app integration is still required. This repository intentionally keeps the control plane loopback-only until that transport is implemented and reviewed.

## Remaining work

- Persist approvals securely or invalidate all approvals on restart (current behavior is invalidation).
- Add human identity separation and a stronger local approval broker.
- Add streaming logs and durable job history/recovery.
- Add build/test templates for .NET, Python and Node.js.
- Add durable job history and recovery after service restarts.
- Add build/test templates for common .NET, Python, Node.js and Git workflows.
- Add end-to-end Windows tests on a real user device.
- Implement a secure remote connection and device pairing before ChatGPT can reach the PC.


## ChatGPT Desktop local plugin

The repository includes a local plugin package under `plugins/bnsh-windows-agent`. The Windows installer registers it in the user's personal marketplace at `%USERPROFILE%\\.agents\\plugins\\marketplace.json` and copies the plugin to `%USERPROFILE%\\.codex\\plugins\\bnsh-windows-agent`.

The plugin launches `powershell.exe` with `scripts/start-local-mcp.ps1`, which reads the installed agent root from `%LOCALAPPDATA%\\WindowsAIAgent\\agent-root.txt`, checks the local REST API health endpoint, and starts `python -m agent.mcp_server` with `BNSH_MCP_TRANSPORT=stdio`. ChatGPT Desktop communicates with that local process over stdio. The MCP process calls the authenticated loopback REST API; no remote relay or inbound listener is required for this connection.

After installation, restart ChatGPT Desktop, install BNSh Windows Agent from the BNSh Local personal marketplace, and use it in a local Desktop thread. Local stdio plugins are desktop-only and do not work from ChatGPT web or mobile. The plugin registration and stdio protocol are covered by CI; actual ChatGPT Desktop UI installation and use still require device acceptance testing.
