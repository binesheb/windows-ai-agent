# Security Policy

## Threat model

This agent controls a local Windows workstation for an authorized user. The security goal is to prevent an AI request, malicious input, compromised dependency, or remote caller from obtaining unintended control.

## Non-negotiable defaults

- Bind REST and HTTP MCP listeners to `127.0.0.1` only. The ChatGPT Desktop plugin uses a local stdio process; do not expose it through a public tunnel.
- Deny capabilities unless explicitly enabled.
- Require authentication for protected endpoints.
- Require exact-action approval for PowerShell execution.
- Keep tokens outside the repository and never print them in installer output.
- Log security-relevant actions without logging script contents or credentials.
- Provide a local stop/uninstall mechanism.
- Never expose the current listeners through a public tunnel or router port-forward.

## PowerShell execution boundary

PowerShell is disabled by default. If an administrator enables it, scripts run with the permissions of the Windows account hosting the agent. The working directory is only the process starting directory; it is not a sandbox or filesystem/network boundary.

Approval requests expire, bind to the exact action, and are single-use. The approval queue is in-memory and is lost on restart. The Approval Center currently uses the same local agent token; it is not a separate Windows security identity. A dedicated Windows broker/service identity and independent approval channel are required before any remote control is implemented. The local ChatGPT Desktop plugin is a same-PC integration and is unavailable in web/mobile threads.

## Workspace and Git boundary

Filesystem writes require both an enabled capability and an explicit write workspace. Git is limited to local status/diff/log/branch/add/commit operations inside write-enabled workspaces; push/pull/fetch are not exposed. Git working-tree and metadata directories are checked against workspace boundaries. Enabling Git should still be limited to repositories whose contents and local Git configuration are trusted.

## Reporting vulnerabilities

Do not publish credentials, tokens, private keys, or exploits against real machines in public issues. Report security-sensitive defects privately to the repository owner and include reproduction steps, affected component, impact, and mitigation where possible.
