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
- PowerShell runs with a 120-second maximum timeout, a 64 KiB script limit, and a maximum 1 MiB output capture per stream.
- Workspace-scoped filesystem writes are exposed through `write_file`, but remain disabled by default and require an explicit `access: write` workspace plus the `filesystem_write` policy capability. Process control, service control, Docker, and network-control tools are not exposed yet. Git is limited to `status`, `diff`, `log`, `branch`, `add`, and `commit` inside write-enabled workspaces; remote Git operations are not exposed.

The approval queue is currently in memory. Restarting the agent invalidates pending approvals. This is fail-closed, but persistent approval storage is still future work.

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

## PowerShell approval workflow

1. An MCP client calls `request_powershell_approval` with the exact script and execution limits.
2. The local user opens `http://127.0.0.1:8765/approval-ui`, connects using the local token, reviews the script, and selects Approve or Deny.
3. The MCP client checks status with `get_powershell_approval_status`.
4. Only after approval, it calls `execute_approved_powershell` with the same script and limits. Any change to the script or limits invalidates the approval.
5. The approval is consumed atomically before execution. A retry requires a new approval.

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
- Add workspace-scoped file write operations.
- Add Git operations constrained to approved workspaces.
- Add end-to-end Windows tests on a real user device.
- Implement a secure remote connection and device pairing before ChatGPT can reach the PC.
