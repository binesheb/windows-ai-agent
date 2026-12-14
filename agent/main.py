from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import psutil
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from agent.audit.context import set_caller, set_request_context
from agent.audit.logger import AuditLogger
from agent.core.approval import ApprovalManager
from agent.core.auth import get_or_create_token, token_matches, token_path
from agent.core.capabilities import all_capabilities
from agent.core.config import filesystem_settings, filesystem_workspaces, load_config
from agent.core.paths import evaluate_path
from agent.core.policy import PolicyEngine
from agent.system.filesystem import list_directory, read_text_file
from agent.system.inventory import get_system_inventory
from agent.system.services import get_service_inventory



class PowerShellExecution(BaseModel):
    approval_id: str = Field(min_length=8, max_length=100)
    command: str = Field(min_length=1, max_length=65536)
    timeout_seconds: int = Field(default=30, ge=1, le=120)
    output_limit_bytes: int = Field(default=262144, ge=1024, le=1048576)


@app.post("/powershell/execute")
def powershell_execute(
    payload: PowerShellExecution,
    _: str = Depends(require_authentication),
) -> dict:
    decision = policy.evaluate("powershell")
    if not decision.allowed:
        audit_logger.record(
            "powershell.execute", "denied",
            details={"reason": decision.reason},
        )
        raise HTTPException(status_code=403, detail=decision.reason)

    approved_action = {
        "command": payload.command,
        "timeout_seconds": payload.timeout_seconds,
        "output_limit_bytes": payload.output_limit_bytes,
    }
    try:
        consumed = approvals.consume(
            payload.approval_id,
            "powershell",
            approved_action,
        )
    except ValueError as exc:
        audit_logger.record(
            "powershell.execute", "denied",
            details={"approval_id": payload.approval_id, "reason": str(exc)},
        )
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    from agent.system.powershell import run_powershell

    import hashlib
    command_sha256 = hashlib.sha256(payload.command.encode("utf-8")).hexdigest()
    try:
        result = run_powershell(
            payload.command,
            timeout_seconds=payload.timeout_seconds,
            output_limit_bytes=payload.output_limit_bytes,
        )
    except (RuntimeError, ValueError, OSError) as exc:
        audit_logger.record(
            "powershell.execute", "error",
            details={
                "approval_id": consumed.request_id,
                "command_sha256": command_sha256,
                "error_type": type(exc).__name__,
            },
        )
        raise HTTPException(status_code=501, detail=str(exc)) from exc

    audit_logger.record(
        "powershell.execute",
        "timeout" if result.timed_out else ("success" if result.exit_code == 0 else "failed"),
        details={
            "approval_id": consumed.request_id,
            "command_sha256": command_sha256,
            "exit_code": result.exit_code,
            "duration_ms": result.duration_ms,
            "timed_out": result.timed_out,
            "output_truncated": result.output_truncated,
        },
    )
    return {
        "executable": result.executable,
        "exit_code": result.exit_code,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "duration_ms": result.duration_ms,
        "timed_out": result.timed_out,
        "output_truncated": result.output_truncated,
        "approval_status": consumed.status,
    }
