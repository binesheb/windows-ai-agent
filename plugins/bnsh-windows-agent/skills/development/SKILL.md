---
name: bnsh-windows-development
description: Use the local BNSh Windows Agent to inspect, edit, build, test, and diagnose software on this Windows PC.
---

# BNSh Windows development workflow

Use these tools only when the BNSh Windows Agent plugin is connected and the local user has installed the agent.

## Start safely

1. Call `get_capabilities` and `list_workspaces` before touching the machine.
2. Confirm the target project is inside a configured workspace. A read workspace is not writable.
3. Never ask the user to paste the local agent token into chat.
4. Do not assume access to the PC if the MCP tools are unavailable.

## File and Git work

- Use the filesystem tools only within the configured workspaces.
- Use the Git tools for local status, diff, log, branch, add, and commit operations only.
- Do not attempt push, pull, or fetch through the local agent.
- Inspect diffs and test results before committing.

## PowerShell and build/test jobs

- PowerShell is not a sandbox. It runs with the Windows account's permissions.
- A working directory is only the starting directory, not a filesystem or network boundary.
- For a long-running build/test operation, call `request_build_job_approval` with the exact script, working directory, timeout, and output limit.
- The local user must review and approve the request in the local Approval Center. Never attempt to approve the request through MCP.
- After approval, call `start_approved_build_job` with the exact same action and approval ID.
- Poll `get_job` for status and bounded output. Use `cancel_job` if the operation must stop.
- If the user does not approve, do not retry with a different script or capability.

## Verification loop

1. Inspect the existing project and its build/test instructions.
2. Make the smallest necessary change.
3. Run the relevant build and tests.
4. Read all failures and diagnostics.
5. Fix the cause, rerun tests, and verify the final diff.
6. Report what was actually executed and what remains unverified.

Never claim a build, test, or system operation succeeded unless the tool result confirms it.
