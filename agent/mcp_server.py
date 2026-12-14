"""MCP bridge for the Windows AI Agent.

This bridge exposes the existing security-controlled read capabilities through
Model Context Protocol. It deliberately does not expose arbitrary command
execution or write/control operations.

Run locally with:
    python -m agent.mcp_server

The server listens on 127.0.0.1:8766 and uses the same local agent token as
the REST API, supplied as an MCP Bearer token.
"""

from __future__ import annotations

import os
from typing import Any

import httpx

from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.fastmcp import FastMCP
from pydantic import AnyHttpUrl

from agent.core.auth import get_or_create_token, token_matches
from agent.core.config import filesystem_settings, filesystem_workspaces, filesystem_write_settings
from agent.core.paths import evaluate_path
from agent.core.policy import PolicyEngine
from agent.system.filesystem import list_directory as list_directory_entries, read_text_file
from agent.system.inventory import get_system_inventory
from agent.system.services import get_service_inventory


MCP_HOST = "127.0.0.1"
MCP_PORT = 8766
MCP_RESOURCE_URL = f"http://{MCP_HOST}:{MCP_PORT}/mcp"
AGENT_API_URL = "http://127.0.0.1:8765"


class LocalAgentTokenVerifier(TokenVerifier):
    """Validate the same locally generated secret used by the REST API."""

    async def verify_token(self, token: str) -> AccessToken | None:
        if not token_matches(token):
            return None
        return AccessToken(
            token=token,
            client_id="local-ai",
            scopes=["windows:read", "windows:execute"],
            resource=MCP_RESOURCE_URL,
        )


policy = PolicyEngine()

mcp = FastMCP(
    "Windows AI Agent",
    instructions=(
        "Security-first Windows computer access. Read-only inspection plus explicitly "
        "approval-gated PowerShell. The local user must approve each exact operation. "
        "Never assume a disabled capability is available."
    ),
    stateless_http=True,
    json_response=True,
    token_verifier=LocalAgentTokenVerifier(),
    auth=AuthSettings(
        issuer_url=AnyHttpUrl("https://localhost.invalid"),
        resource_server_url=AnyHttpUrl(MCP_RESOURCE_URL),
        required_scopes=["windows:read"],
        validate_token_resource=True,
    ),
)

# FastMCP's current direct-execution API reads the bind settings from
# mcp.settings. Passing host/port to mcp.run() is not supported in the
# installed SDK version.
mcp.settings.host = MCP_HOST
mcp.settings.port = MCP_PORT


def _require(capability: str) -> None:
    decision = policy.evaluate(capability)
    if not decision.allowed:
        raise PermissionError(decision.reason)


@mcp.tool()
def get_system() -> dict[str, Any]:
    """Inspect basic Windows system health and hardware information."""
    _require("system_inventory")
    return get_system_inventory()


@mcp.tool()
def list_processes(limit: int = 250) -> dict[str, Any]:
    """List currently running processes without controlling them."""
    _require("process_read")
    from agent.main import get_process_inventory

    processes = get_process_inventory(limit)
    return {"count": len(processes), "processes": processes}


@mcp.tool()
def list_services(limit: int = 500) -> dict[str, Any]:
    """List Windows services without starting, stopping, or changing them."""
    _require("service_read")
    services = get_service_inventory(limit)
    return {"count": len(services), "services": services}


@mcp.tool()
def list_workspaces() -> dict[str, Any]:
    """Return configured filesystem workspaces and their access modes."""
    _require("filesystem_read")
    read_roots, _, _ = filesystem_settings()
    write_roots, _ = filesystem_write_settings()
    result = []
    for workspace in filesystem_workspaces():
        roots = write_roots if workspace["access"] == "write" else read_roots
        decision = evaluate_path(workspace["path"], roots)
        result.append(
            {
                "name": workspace["name"],
                "path": decision.normalized,
                "access": workspace["access"],
                "allowed": decision.allowed,
                "reason": decision.reason,
            }
        )
    return {"count": len(result), "workspaces": result}


def _list_directory(path: str, limit: int = 500) -> dict[str, Any]:
    """List entries after policy and workspace checks (kept independently testable)."""
    _require("filesystem_read")
    roots, _, configured_limit = filesystem_settings()
    decision = evaluate_path(path, roots)
    if not decision.allowed:
        raise PermissionError(decision.reason)
    from pathlib import Path

    target = Path(decision.normalized)
    if not target.is_dir():
        raise ValueError("Path is not a directory")
    entries = list_directory_entries(target, min(max(limit, 1), configured_limit))
    return {"path": str(target), "count": len(entries), "entries": entries}


@mcp.tool()
def list_directory(path: str = ".", limit: int = 500) -> dict[str, Any]:
    """List files and directories inside an authorized workspace."""
    return _list_directory(path, limit)


@mcp.tool()
def read_file(path: str) -> dict[str, Any]:
    """Read a text file inside an authorized workspace."""
    _require("filesystem_read")
    roots, max_read_bytes, _ = filesystem_settings()
    decision = evaluate_path(path, roots)
    if not decision.allowed:
        raise PermissionError(decision.reason)
    from pathlib import Path

    return read_text_file(Path(decision.normalized), max_read_bytes)


@mcp.tool()
def get_capabilities() -> dict[str, Any]:
    """Return the agent's current capability and policy state."""
    from agent.core.capabilities import all_capabilities

    result = []
    for item in all_capabilities():
        decision = policy.evaluate(str(item["name"]))
        result.append(
            {
                **item,
                "enabled": decision.allowed,
                "requires_approval": decision.requires_approval,
                "policy_reason": decision.reason,
            }
        )
    return {"capabilities": result}


def _agent_api(method: str, path: str, *, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    """Call the loopback-only REST API using the local agent credential."""
    headers = {"X-Agent-Token": get_or_create_token()}
    try:
        with httpx.Client(base_url=AGENT_API_URL, headers=headers, timeout=15.0) as client:
            response = client.request(method, path, json=payload)
            response.raise_for_status()
            return response.json()
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text[:1000]
        raise RuntimeError(f"Local agent API returned HTTP {exc.response.status_code}: {detail}") from exc
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Cannot reach the local Windows AI Agent API: {exc}") from exc


@mcp.tool()
def git_operation(
    repository_path: str,
    operation: str,
    paths: list[str] | None = None,
    message: str = "",
) -> dict[str, Any]:
    """Run a limited Git operation inside a configured write-enabled workspace."""
    _require("git")
    return _agent_api(
        "POST",
        "/git/operation",
        payload={
            "repository_path": repository_path,
            "operation": operation,
            "paths": paths or [],
            "message": message,
        },
    )


@mcp.tool()
def write_file(path: str, content: str) -> dict[str, Any]:
    """Create or replace a UTF-8 file in a configured write-enabled workspace."""
    _require("filesystem_write")
    if len(content.encode("utf-8")) > 1_048_576:
        raise ValueError("File content exceeds the 1 MiB MCP limit")
    return _agent_api(
        "POST",
        "/filesystem/write",
        payload={"path": path, "content": content},
    )


@mcp.tool()
def request_powershell_approval(
    command: str,
    timeout_seconds: int = 30,
    output_limit_bytes: int = 262144,
) -> dict[str, Any]:
    """Request human approval for one exact PowerShell script.

    The user must approve or deny it in the local Approval Center. This MCP
    bridge intentionally has no tool for approving its own requests.
    """
    _require("powershell")
    if not command.strip() or len(command.encode("utf-8")) > 65536:
        raise ValueError("Command must contain 1 to 65536 UTF-8 bytes")
    if not 1 <= timeout_seconds <= 120:
        raise ValueError("Timeout must be between 1 and 120 seconds")
    if not 1024 <= output_limit_bytes <= 1048576:
        raise ValueError("Output limit must be between 1 KiB and 1 MiB")
    action = {
        "command": command,
        "timeout_seconds": timeout_seconds,
        "output_limit_bytes": output_limit_bytes,
    }
    request = _agent_api(
        "POST",
        "/approvals",
        payload={
            "capability": "powershell",
            "reason": "ChatGPT requested a PowerShell operation. Review the exact script before approving.",
            "action": action,
        },
    )
    return {
        "approval_id": request["request_id"],
        "status": request["status"],
        "expires_at": request["expires_at"],
        "approval_center": "http://127.0.0.1:8765/approval-ui",
        "instruction": "Review and approve this exact operation in the local Approval Center. The MCP bridge cannot approve it.",
    }


@mcp.tool()
def get_powershell_approval_status(approval_id: str) -> dict[str, Any]:
    """Check whether a requested PowerShell operation has been approved."""
    _require("powershell")
    return _agent_api("GET", f"/approvals/{approval_id}")


@mcp.tool()
def execute_approved_powershell(
    approval_id: str,
    command: str,
    timeout_seconds: int = 30,
    output_limit_bytes: int = 262144,
) -> dict[str, Any]:
    """Execute a script only after the local user approves its exact contents."""
    _require("powershell")
    return _agent_api(
        "POST",
        "/powershell/execute",
        payload={
            "approval_id": approval_id,
            "command": command,
            "timeout_seconds": timeout_seconds,
            "output_limit_bytes": output_limit_bytes,
        },
    )


@mcp.tool()
def request_build_job_approval(
    command: str,
    working_directory: str,
    timeout_seconds: int = 600,
    output_limit_bytes: int = 1048576,
) -> dict[str, Any]:
    """Request local-user approval for a long-running build/test script."""
    _require("powershell")
    if not command.strip() or len(command.encode("utf-8")) > 65536:
        raise ValueError("Command must contain 1 to 65536 UTF-8 bytes")
    if not 1 <= timeout_seconds <= 1800:
        raise ValueError("Timeout must be between 1 and 1800 seconds")
    if not 1024 <= output_limit_bytes <= 1048576:
        raise ValueError("Output limit must be between 1 KiB and 1 MiB")
    action = {
        "command": command,
        "working_directory": working_directory,
        "timeout_seconds": timeout_seconds,
        "output_limit_bytes": output_limit_bytes,
    }
    request = _agent_api(
        "POST",
        "/approvals",
        payload={
            "capability": "powershell",
            "reason": "ChatGPT requested a long-running build/test job. Review the exact script and working directory.",
            "action": action,
        },
    )
    return {
        "approval_id": request["request_id"],
        "status": request["status"],
        "expires_at": request["expires_at"],
        "approval_center": "http://127.0.0.1:8765/approval-ui",
        "instruction": "Review and approve this exact build/test job in the local Approval Center. The MCP bridge cannot approve it.",
    }


@mcp.tool()
def start_approved_build_job(
    approval_id: str,
    command: str,
    working_directory: str,
    timeout_seconds: int = 600,
    output_limit_bytes: int = 1048576,
) -> dict[str, Any]:
    """Start a build/test job after the local user approves its exact action."""
    _require("powershell")
    return _agent_api(
        "POST",
        "/jobs/powershell",
        payload={
            "approval_id": approval_id,
            "command": command,
            "working_directory": working_directory,
            "timeout_seconds": timeout_seconds,
            "output_limit_bytes": output_limit_bytes,
        },
    )


@mcp.tool()
def get_job(job_id: str) -> dict[str, Any]:
    """Get a build/test job's current status and bounded output."""
    _require("process_read")
    return _agent_api("GET", f"/jobs/{job_id}")


@mcp.tool()
def list_jobs(limit: int = 20) -> dict[str, Any]:
    """List recent build/test jobs."""
    _require("process_read")
    if not 1 <= limit <= 50:
        raise ValueError("Limit must be between 1 and 50")
    return _agent_api("GET", f"/jobs?limit={limit}")


@mcp.tool()
def cancel_job(job_id: str) -> dict[str, Any]:
    """Request cancellation of a running build/test job, even if execution is disabled."""
    return _agent_api("POST", f"/jobs/{job_id}/cancel")


def selected_transport() -> str:
    """Select HTTP or local stdio transport without exposing a network listener."""
    transport = os.environ.get("BNSH_MCP_TRANSPORT", "streamable-http").strip().lower()
    if transport not in {"stdio", "streamable-http"}:
        raise ValueError("BNSH_MCP_TRANSPORT must be 'stdio' or 'streamable-http'")
    return transport


if __name__ == "__main__":
    mcp.run(transport=selected_transport())
