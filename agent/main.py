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
from agent.core.config import filesystem_settings, filesystem_workspaces, filesystem_write_settings, load_config
from agent.core.paths import evaluate_path
from agent.core.jobs import jobs as job_manager
from agent.core.policy import PolicyEngine
from agent.system.filesystem import list_directory, read_text_file, write_text_file
from agent.system.inventory import get_system_inventory
from agent.system.services import get_service_inventory

app = FastAPI(title="Windows AI Agent", version="0.5.1", description="Security-first local Windows AI control gateway")
policy = PolicyEngine()
audit_logger = AuditLogger()
approvals = ApprovalManager()

class ApprovalCreate(BaseModel):
    capability: str = Field(min_length=1, max_length=100)
    reason: str = Field(min_length=1, max_length=1000)
    action: dict = Field(default_factory=dict)

class ApprovalDecision(BaseModel):
    decision: str = Field(pattern="^(approved|denied)$")

@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or f"req_{uuid4().hex}"
    set_request_context(request_id)
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response

def _authentication_required() -> bool:
    config = load_config()
    return bool(config.get("agent", {}).get("require_authentication", True))

def require_authentication(x_agent_token: str | None = Header(default=None)) -> str:
    if not _authentication_required():
        set_caller("authentication_disabled_by_policy")
        return "authentication_disabled_by_policy"
    if token_matches(x_agent_token):
        set_caller("local_token")
        audit_logger.record("authentication.success", "success")
        return "local_token"
    audit_logger.record("authentication.failed", "denied", details={"reason": "missing_or_invalid_token"})
    raise HTTPException(status_code=401, detail="Authentication required")

def _mb(value: int) -> float:
    return round(value / (1024**2), 2)

def get_process_inventory(limit: int = 250) -> list[dict]:
    processes = []
    for process in psutil.process_iter(["pid", "name", "username", "exe", "status", "memory_info", "cpu_percent"]):
        try:
            info = process.info
            memory_info = info.get("memory_info")
            processes.append({"pid": info.get("pid"), "name": info.get("name"), "username": info.get("username"), "executable": info.get("exe"), "status": info.get("status"), "memory_mb": _mb(memory_info.rss) if memory_info else None, "cpu_percent": info.get("cpu_percent")})
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    processes.sort(key=lambda item: item["pid"] or 0)
    return processes[:limit]

def _capability_snapshot() -> list[dict[str, object]]:
    snapshot = []
    for item in all_capabilities():
        decision = policy.evaluate(str(item["name"]))
        snapshot.append({**item, "enabled": decision.allowed, "requires_approval": decision.requires_approval, "policy_reason": decision.reason})
    return snapshot

@app.get("/")
def root() -> dict:
    return {"name": "Windows AI Agent", "version": "0.5.1", "mode": "READ_ONLY", "status": "online"}

@app.get("/health")
def health() -> dict:
    return {"status": "healthy", "mode": "READ_ONLY"}

@app.get("/approval-ui", response_class=HTMLResponse, include_in_schema=False)
def approval_ui() -> HTMLResponse:
    html_path = Path(__file__).parent / "web" / "approval.html"
    if not html_path.is_file():
        raise HTTPException(status_code=404, detail="Approval UI is not installed")
    return HTMLResponse(html_path.read_text(encoding="utf-8"))

@app.get("/auth/status")
def auth_status() -> dict:
    required = _authentication_required()
    token = get_or_create_token()
    return {"required": required, "configured": bool(token), "scheme": "X-Agent-Token" if required else None, "token_path": token_path() if required else None}

@app.get("/capabilities")
def capabilities(_: str = Depends(require_authentication)) -> dict:
    return {"capabilities": all_capabilities()}

@app.get("/capabilities/{capability}")
def capability(capability: str, _: str = Depends(require_authentication)) -> dict:
    decision = policy.evaluate(capability)
    audit_logger.record("policy.evaluate", "success", details={"capability": capability, "allowed": decision.allowed, "requires_approval": decision.requires_approval})
    return {"capability": capability, "allowed": decision.allowed, "requires_approval": decision.requires_approval, "risk": decision.risk.value if decision.risk else None, "reason": decision.reason}

@app.get("/approvals")
def pending_approvals(_: str = Depends(require_authentication)) -> dict:
    return {"requests": [request.__dict__ for request in approvals.list_pending()]}

@app.post("/approvals", status_code=201)
def create_approval(payload: ApprovalCreate, caller: str = Depends(require_authentication)) -> dict:
    decision = policy.evaluate(payload.capability)
    if not decision.allowed:
        audit_logger.record("approval.create", "denied", details={"capability": payload.capability, "reason": decision.reason})
        raise HTTPException(status_code=403, detail=decision.reason)
    if not decision.requires_approval:
        raise HTTPException(status_code=400, detail="Capability does not require approval")
    request = approvals.create(payload.capability, payload.reason, caller=caller, action=payload.action)
    audit_logger.record("approval.create", "pending", details={"approval_id": request.request_id, "capability": request.capability})
    return request.__dict__

@app.get("/approvals/{request_id}")
def get_approval(request_id: str, _: str = Depends(require_authentication)) -> dict:
    request = approvals.get(request_id)
    if request is None:
        raise HTTPException(status_code=404, detail="Approval request not found")
    return request.__dict__

@app.post("/approvals/{request_id}/decision")
def decide_approval(request_id: str, payload: ApprovalDecision, _: str = Depends(require_authentication)) -> dict:
    try:
        request = approvals.decide(request_id, payload.decision)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if request is None:
        raise HTTPException(status_code=404, detail="Approval request not found")
    audit_logger.record("approval.decision", request.status, details={"approval_id": request.request_id, "decided_by": request.decided_by})
    return request.__dict__

@app.get("/system")
def system(_: str = Depends(require_authentication)) -> dict:
    decision = policy.evaluate("system_inventory")
    if not decision.allowed: raise HTTPException(status_code=403, detail=decision.reason)
    result = get_system_inventory(); audit_logger.record("system.inventory", "success"); return result

@app.get("/processes")
def processes(limit: int = Query(default=250, ge=1, le=500), _: str = Depends(require_authentication)) -> dict:
    decision = policy.evaluate("process_read")
    if not decision.allowed: raise HTTPException(status_code=403, detail=decision.reason)
    result = get_process_inventory(limit); audit_logger.record("process.inventory", "success", details={"count": len(result), "limit": limit}); return {"count": len(result), "processes": result}

@app.get("/services")
def services(limit: int = Query(default=500, ge=1, le=1000), _: str = Depends(require_authentication)) -> dict:
    decision = policy.evaluate("service_read")
    if not decision.allowed: raise HTTPException(status_code=403, detail=decision.reason)
    try: result = get_service_inventory(limit)
    except RuntimeError as exc: raise HTTPException(status_code=501, detail=str(exc)) from exc
    audit_logger.record("service.inventory", "success", details={"count": len(result), "limit": limit}); return {"count": len(result), "services": result}

@app.get("/workspaces")
def workspaces(_: str = Depends(require_authentication)) -> dict:
    configured = filesystem_workspaces(); read_roots, _, _ = filesystem_settings(); write_roots, _ = filesystem_write_settings(); resolved = []
    for workspace in configured:
        roots = write_roots if workspace["access"] == "write" else read_roots
        path_decision = evaluate_path(workspace["path"], roots)
        resolved.append({"name": workspace["name"], "path": path_decision.normalized, "access": workspace["access"], "allowed": path_decision.allowed, "reason": path_decision.reason})
    return {"count": len(resolved), "workspaces": resolved}

@app.get("/resources")
def resources(_: str = Depends(require_authentication)) -> dict:
    read_roots, _, _ = filesystem_settings(); write_roots, _ = filesystem_write_settings(); workspace_items = []
    for workspace in filesystem_workspaces():
        roots = write_roots if workspace["access"] == "write" else read_roots
        decision = evaluate_path(workspace["path"], roots)
        workspace_items.append({"name": workspace["name"], "path": decision.normalized, "access": workspace["access"], "allowed": decision.allowed, "reason": decision.reason})
    payload = {"agent": {"name": "Windows AI Agent", "version": "0.5.1", "mode": "read_only"}, "capabilities": _capability_snapshot(), "workspaces": workspace_items}
    return payload

@app.get("/filesystem/check")
def filesystem_check(path: str = Query(..., min_length=1, max_length=4096), _: str = Depends(require_authentication)) -> dict:
    decision = policy.evaluate("filesystem_read")
    if not decision.allowed: raise HTTPException(status_code=403, detail=decision.reason)
    roots, _, _ = filesystem_settings(); path_decision = evaluate_path(path, roots)
    return {"allowed": path_decision.allowed, "path": path_decision.normalized, "reason": path_decision.reason}

@app.get("/filesystem/list")
def filesystem_list(path: str = Query(default=".", min_length=1, max_length=4096), limit: int = Query(default=500, ge=1, le=500), _: str = Depends(require_authentication)) -> dict:
    decision = policy.evaluate("filesystem_read")
    if not decision.allowed: raise HTTPException(status_code=403, detail=decision.reason)
    roots, _, configured_limit = filesystem_settings(); path_decision = evaluate_path(path, roots)
    if not path_decision.allowed: raise HTTPException(status_code=403, detail=path_decision.reason)
    target = Path(path_decision.normalized)
    if not target.is_dir(): raise HTTPException(status_code=400, detail="Path is not a directory")
    result = list_directory(target, min(limit, configured_limit)); return {"path": str(target), "count": len(result), "entries": result}

@app.get("/filesystem/read")
def filesystem_read(path: str = Query(..., min_length=1, max_length=4096), _: str = Depends(require_authentication)) -> dict:
    decision = policy.evaluate("filesystem_read")
    if not decision.allowed: raise HTTPException(status_code=403, detail=decision.reason)
    roots, max_read_bytes, _ = filesystem_settings(); path_decision = evaluate_path(path, roots)
    if not path_decision.allowed: raise HTTPException(status_code=403, detail=path_decision.reason)
    target = Path(path_decision.normalized)
    try: result = read_text_file(target, max_read_bytes)
    except FileNotFoundError as exc: raise HTTPException(status_code=404, detail="File not found") from exc
    except ValueError as exc: raise HTTPException(status_code=413, detail=str(exc)) from exc
    except (OSError, PermissionError) as exc: raise HTTPException(status_code=403, detail="File cannot be read") from exc
    return result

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
        "cancelled": result.cancelled,
        "approval_status": consumed.status,
    }

class FileWriteRequest(BaseModel):
    path: str = Field(min_length=1, max_length=4096)
    content: str = Field(max_length=1048576)


@app.post("/filesystem/write")
def filesystem_write(
    payload: FileWriteRequest,
    _: str = Depends(require_authentication),
) -> dict:
    decision = policy.evaluate("filesystem_write")
    if not decision.allowed:
        audit_logger.record(
            "filesystem.write", "denied",
            details={"reason": decision.reason},
        )
        raise HTTPException(status_code=403, detail=decision.reason)

    roots, max_write_bytes = filesystem_write_settings()
    if not roots:
        raise HTTPException(
            status_code=403,
            detail="No workspace is configured with access: write",
        )
    path_decision = evaluate_path(payload.path, roots)
    if not path_decision.allowed:
        audit_logger.record(
            "filesystem.write", "denied",
            details={"path": path_decision.normalized, "reason": path_decision.reason},
        )
        raise HTTPException(status_code=403, detail=path_decision.reason)

    try:
        result = write_text_file(
            Path(path_decision.normalized),
            payload.content,
            max_write_bytes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except (OSError, PermissionError) as exc:
        raise HTTPException(status_code=500, detail="File write failed") from exc

    audit_logger.record(
        "filesystem.write", "success",
        details={
            "path": result["path"],
            "size_bytes": result["size_bytes"],
            "sha256": result["sha256"],
        },
    )
    return result

class GitOperationRequest(BaseModel):
    repository_path: str = Field(min_length=1, max_length=4096)
    operation: str = Field(min_length=1, max_length=20)
    paths: list[str] = Field(default_factory=list, max_length=100)
    message: str = Field(default="", max_length=500)


@app.post("/git/operation")
def git_operation(
    payload: GitOperationRequest,
    _: str = Depends(require_authentication),
) -> dict:
    decision = policy.evaluate("git")
    if not decision.allowed:
        audit_logger.record(
            "git.operation", "denied",
            details={"operation": payload.operation, "reason": decision.reason},
        )
        raise HTTPException(status_code=403, detail=decision.reason)

    roots, _ = filesystem_write_settings()
    if not roots:
        raise HTTPException(
            status_code=403,
            detail="No workspace is configured with access: write",
        )

    from agent.system.git import run_git_operation

    try:
        result = run_git_operation(
            payload.repository_path,
            payload.operation,
            allowed_roots=roots,
            paths=payload.paths,
            message=payload.message,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc

    audit_logger.record(
        "git.operation",
        "timeout" if result["timed_out"] else ("success" if result["exit_code"] == 0 else "failed"),
        details={
            "operation": result["operation"],
            "repository": result["repository"],
            "exit_code": result["exit_code"],
            "duration_ms": result["duration_ms"],
            "output_truncated": result["output_truncated"],
        },
    )
    return result

class PowerShellJobRequest(BaseModel):
    approval_id: str = Field(min_length=8, max_length=100)
    command: str = Field(min_length=1, max_length=65536)
    working_directory: str = Field(min_length=1, max_length=4096)
    timeout_seconds: int = Field(default=600, ge=1, le=1800)
    output_limit_bytes: int = Field(default=1048576, ge=1024, le=1048576)


@app.post("/jobs/powershell", status_code=202)
def start_powershell_job(
    payload: PowerShellJobRequest,
    _: str = Depends(require_authentication),
) -> dict:
    decision = policy.evaluate("powershell")
    if not decision.allowed:
        raise HTTPException(status_code=403, detail=decision.reason)

    roots, _ = filesystem_write_settings()
    if not roots:
        raise HTTPException(
            status_code=403,
            detail="No workspace is configured with access: write",
        )
    directory_decision = evaluate_path(payload.working_directory, roots)
    if not directory_decision.allowed:
        raise HTTPException(status_code=403, detail=directory_decision.reason)
    if not Path(directory_decision.normalized).is_dir():
        raise HTTPException(status_code=400, detail="Working directory does not exist")

    approved_action = {
        "command": payload.command,
        "working_directory": payload.working_directory,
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
            "powershell.job.start", "denied",
            details={"approval_id": payload.approval_id, "reason": str(exc)},
        )
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    try:
        job = job_manager.start(
            payload.command,
            payload.working_directory,
            allowed_roots=roots,
            timeout_seconds=payload.timeout_seconds,
            output_limit_bytes=payload.output_limit_bytes,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc

    audit_logger.record(
        "powershell.job.start", "queued",
        details={
            "job_id": job.job_id,
            "approval_id": consumed.request_id,
            "command_sha256": job.command_sha256,
            "working_directory": job.working_directory,
            "timeout_seconds": job.timeout_seconds,
        },
    )
    return {
        "job_id": job.job_id,
        "status": job.status,
        "working_directory": job.working_directory,
        "timeout_seconds": job.timeout_seconds,
        "output_limit_bytes": job.output_limit_bytes,
    }


@app.get("/jobs")
def list_jobs(
    limit: int = Query(default=20, ge=1, le=50),
    _: str = Depends(require_authentication),
) -> dict:
    return {"jobs": job_manager.list(limit)}


@app.get("/jobs/{job_id}")
def get_job(
    job_id: str,
    _: str = Depends(require_authentication),
) -> dict:
    job = job_manager.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.post("/jobs/{job_id}/cancel")
def cancel_job(
    job_id: str,
    _: str = Depends(require_authentication),
) -> dict:
    job = job_manager.cancel(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    audit_logger.record(
        "powershell.job.cancel",
        job["status"],
        details={"job_id": job_id},
    )
    return job

