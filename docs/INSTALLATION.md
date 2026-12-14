# Windows installation and operation

This guide installs the local BNSh Windows AI Agent on Windows 10/11. PR #10 is still a draft, so the tested implementation is on the fix/mcp-directory-listing branch; clone that branch as shown below. It runs as the signed-in user through Task Scheduler; administrator privileges are not required.

## Prerequisites

- Windows 10 or Windows 11.
- Git for Windows.
- Python 3.11, 3.12, or 3.13.
- A signed-in interactive Windows user session.

The installer does not install Python or Git automatically.

## Clone and install

Open PowerShell:

\`\`\`powershell
git clone --branch fix/mcp-directory-listing --single-branch https://github.com/binesheb/windows-ai-agent.git
Set-Location .\windows-ai-agent
Set-ExecutionPolicy -Scope Process Bypass
.\tools\install.ps1
\`\`\`

The installer:
1. Selects Python 3.11–3.13 and creates \`.venv\`.
2. Installs \`requirements.txt\` and runs \`pip check\`.
3. Creates the local agent credential without printing its value.
4. Registers a Limited-privilege logon task named \`BNSh Windows AI Agent\`.
5. Starts the REST API and MCP server on loopback and checks the REST health endpoint.

No administrator elevation is requested. Both listeners bind to loopback:
- REST API: \`http://127.0.0.1:8765\`
- MCP: \`http://127.0.0.1:8766/mcp\`

## Verify installation

\`\`\`powershell
Invoke-RestMethod http://127.0.0.1:8765/health
Get-ScheduledTask -TaskName 'BNSh Windows AI Agent'
\`\`\`

Logs and the local credential are stored under:

\`%LOCALAPPDATA%\WindowsAIAgent\`

The credential is in \`auth.token\`. Do not paste it into chat, GitHub, or logs. The installer intentionally does not print the token.

## Configure a development workspace

The default policy is read-only. The default config exposes the repository as a read workspace only. For file writes and local Git operations, edit \`config/agent.yml\` and add a dedicated workspace that already exists:

\`\`\`yaml
filesystem:
  workspaces:
    - name: agent-source
      path: "C:\\Users\\YOUR_USER\\source\\windows-ai-agent"
      access: read
    - name: development
      path: "D:\\BNSh\\workspace"
      access: write
  max_read_bytes: 1048576
  max_write_bytes: 1048576
  max_entries: 500
\`\`\`

Replace the example paths with real folders on the PC. The write workspace must exist before the agent starts. Do not make the entire user profile, Desktop, Documents, or system drive writable.

Then, only if you intend to enable those operations, edit \`policies/default.yml\`:
- \`filesystem_write.enabled: true\` enables writes only inside configured write workspaces.
- \`git.enabled: true\` enables local Git status/diff/log/branch/add/commit inside configured write workspaces.
- \`powershell.enabled: true\` enables arbitrary PowerShell scripts after an approval request is approved in the local Approval Center.

PowerShell is **not a sandbox**. It runs with the Windows account's permissions. The working directory is only the starting directory; it does not restrict filesystem or network access. Review every script before approving it. Keep PowerShell disabled unless you understand and accept this boundary.

Restart the scheduled task after changing configuration:

\`\`\`powershell
Stop-ScheduledTask -TaskName 'BNSh Windows AI Agent'
Start-ScheduledTask -TaskName 'BNSh Windows AI Agent'
\`\`\`

## Approval and build/test jobs

The local Approval Center is at:

\`http://127.0.0.1:8765/approval-ui\`

A PowerShell operation must be requested, reviewed and approved before it can execute. Approval records expire after five minutes, bind to the exact action, and can be consumed once.

- Direct PowerShell requests: maximum 120 seconds.
- Asynchronous build/test jobs: maximum 30 minutes.
- Maximum concurrent jobs: 2.
- Maximum retained job records: 50 (in memory).
- Captured output: maximum 1 MiB per stream.
- Job cancellation is available as a safety action.

Approvals and job history are in-memory and are lost when the agent restarts. The Approval Center uses the same local agent token; it is not a separate Windows security identity. Do not expose the listeners to the network.

## Local MCP client

A local MCP client can connect to \`http://127.0.0.1:8766/mcp\` using a Bearer token read locally from \`%LOCALAPPDATA%\WindowsAIAgent\auth.token\`. Configure that client according to its own MCP transport settings. Never put the token in this repository.

ChatGPT does not automatically gain access to a localhost MCP server. A secure outbound relay, device pairing, and a separate Windows approval broker are still required before ChatGPT can control this PC remotely. Do not expose ports 8765 or 8766 or use a public tunnel with the current design.

## Update

\`\`\`powershell
.\tools\update.ps1 -CheckOnly
.\tools\update.ps1
\`\`\`

The updater refuses to overwrite local Git changes and rejects an unexpected origin. It fast-forwards from \`origin/main\`, updates Python dependencies, checks them, and restarts the scheduled task if it is registered.

## Stop and uninstall

Stop the agent:

\`\`\`powershell
.\tools\stop-agent.ps1
\`\`\`

Remove the scheduled task but preserve the credential and logs:

\`\`\`powershell
.\tools\uninstall.ps1
\`\`\`

Remove the scheduled task, local token/log data, and repository virtual environment:

\`\`\`powershell
.\tools\uninstall.ps1 -PurgeData
\`\`\`

The repository and all project/workspace files are preserved. `-PurgeData` also removes the ignored audit-log directory but never removes source or workspace files.

## Reset

Rotate the local credential:

\`\`\`powershell
.\tools\reset.ps1 -RotateToken
\`\`\`

Clear agent logs:

\`\`\`powershell
.\tools\reset.ps1 -ClearLogs
\`\`\`

Do both:

\`\`\`powershell
.\tools\reset.ps1 -RotateToken -ClearLogs
\`\`\`

Reset never deletes project files or workspace contents. After rotating the token, restart the agent and read the newly generated token locally.

## Troubleshooting

- API does not start: inspect \`%LOCALAPPDATA%\WindowsAIAgent\logs\api.stderr.log\`.
- MCP does not start: inspect \`%LOCALAPPDATA%\WindowsAIAgent\logs\mcp.stderr.log\`.
- Dependency failure: run \`.venv\\Scripts\\python.exe -m pip check\`.
- Health check failure: run \`.\tools\stop-agent.ps1\`, then \`.\tools\install.ps1\`.
- Port conflict: confirm no other process is listening on 127.0.0.1:8765 or 127.0.0.1:8766.

This installation workflow has passed PowerShell syntax validation in CI, but has not yet been executed on the user's physical Windows PC. Complete the device acceptance test before enabling development capabilities or attempting remote access.
