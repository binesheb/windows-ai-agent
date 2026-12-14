from __future__ import annotations

import hashlib
import threading
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from secrets import token_hex
from typing import Any

from agent.core.paths import evaluate_path
from agent.system.powershell import (
    DEFAULT_OUTPUT_LIMIT_BYTES,
    MAX_OUTPUT_LIMIT_BYTES,
    MAX_TIMEOUT_SECONDS,
    run_powershell,
)


TERMINAL_STATES = {"completed", "failed", "timed_out", "cancelled"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class JobRecord:
    job_id: str
    status: str
    working_directory: str
    command_sha256: str
    created_at: str
    timeout_seconds: int
    output_limit_bytes: int
    started_at: str | None = None
    finished_at: str | None = None
    exit_code: int | None = None
    stdout: str = ""
    stderr: str = ""
    duration_ms: int | None = None
    timed_out: bool = False
    cancelled: bool = False
    output_truncated: bool = False
    error: str | None = None


class JobManager:
    """Bounded in-memory manager for approved long-running PowerShell jobs."""

    def __init__(self, *, max_concurrent: int = 2, max_jobs: int = 50) -> None:
        if max_concurrent < 1 or max_jobs < max_concurrent:
            raise ValueError("Job limits are invalid")
        self._jobs: dict[str, JobRecord] = {}
        self._cancel_events: dict[str, threading.Event] = {}
        self._lock = threading.RLock()
        self._slots = threading.Semaphore(max_concurrent)
        self._max_jobs = max_jobs

    def start(
        self,
        script: str,
        working_directory: str,
        *,
        allowed_roots: list[str],
        timeout_seconds: int = 600,
        output_limit_bytes: int = DEFAULT_OUTPUT_LIMIT_BYTES,
    ) -> JobRecord:
        if not isinstance(script, str) or not script.strip():
            raise ValueError("PowerShell script must not be empty")
        if len(script.encode("utf-8")) > 65_536:
            raise ValueError("PowerShell script exceeds 64 KiB")
        if not 1 <= timeout_seconds <= MAX_TIMEOUT_SECONDS:
            raise ValueError("Timeout must be between 1 and 1800 seconds")
        if not 1024 <= output_limit_bytes <= MAX_OUTPUT_LIMIT_BYTES:
            raise ValueError("Output limit must be between 1 KiB and 1 MiB")

        decision = evaluate_path(working_directory, allowed_roots)
        if not decision.allowed:
            raise PermissionError(decision.reason)
        directory = Path(decision.normalized)
        if not directory.is_dir():
            raise ValueError("Working directory does not exist or is not a directory")

        record = JobRecord(
            job_id=f"job_{token_hex(16)}",
            status="queued",
            working_directory=str(directory),
            command_sha256=hashlib.sha256(script.encode("utf-8")).hexdigest(),
            created_at=_now(),
            timeout_seconds=timeout_seconds,
            output_limit_bytes=output_limit_bytes,
        )
        cancel_event = threading.Event()
        with self._lock:
            if len(self._jobs) >= self._max_jobs:
                for old_id, old in list(self._jobs.items()):
                    if old.status in TERMINAL_STATES:
                        self._jobs.pop(old_id, None)
                        self._cancel_events.pop(old_id, None)
                        break
            if len(self._jobs) >= self._max_jobs:
                raise RuntimeError("Job queue is full; wait for a job to finish")
            self._jobs[record.job_id] = record
            self._cancel_events[record.job_id] = cancel_event

        worker = threading.Thread(
            target=self._run,
            args=(record.job_id, script, directory, timeout_seconds, output_limit_bytes, cancel_event),
            name=f"bnsh-job-{record.job_id[-8:]}",
            daemon=True,
        )
        worker.start()
        return record

    def _run(
        self,
        job_id: str,
        script: str,
        directory: Path,
        timeout_seconds: int,
        output_limit_bytes: int,
        cancel_event: threading.Event,
    ) -> None:
        with self._slots:
            with self._lock:
                current = self._jobs.get(job_id)
                if current is None:
                    return
                if cancel_event.is_set():
                    self._jobs[job_id] = replace(
                        current, status="cancelled", cancelled=True, finished_at=_now()
                    )
                    return
                self._jobs[job_id] = replace(
                    current, status="running", started_at=_now()
                )

            try:
                result = run_powershell(
                    script,
                    timeout_seconds=timeout_seconds,
                    output_limit_bytes=output_limit_bytes,
                    working_directory=directory,
                    cancel_event=cancel_event,
                )
                if result.cancelled:
                    status = "cancelled"
                elif result.timed_out:
                    status = "timed_out"
                elif result.exit_code == 0:
                    status = "completed"
                else:
                    status = "failed"
                update = {
                    "status": status,
                    "finished_at": _now(),
                    "exit_code": result.exit_code,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "duration_ms": result.duration_ms,
                    "timed_out": result.timed_out,
                    "cancelled": result.cancelled,
                    "output_truncated": result.output_truncated,
                }
            except Exception as exc:
                update = {
                    "status": "failed",
                    "finished_at": _now(),
                    "error": f"{type(exc).__name__}: {exc}"[:1000],
                }

            with self._lock:
                current = self._jobs.get(job_id)
                if current is not None:
                    self._jobs[job_id] = replace(current, **update)

    def get(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            record = self._jobs.get(job_id)
            return asdict(record) if record is not None else None

    def list(self, limit: int = 50) -> list[dict[str, Any]]:
        if not 1 <= limit <= 50:
            raise ValueError("Job list limit must be between 1 and 50")
        with self._lock:
            records = list(self._jobs.values())[-limit:]
            summaries: list[dict[str, Any]] = []
            for record in reversed(records):
                item = asdict(record)
                stdout = item.pop("stdout", "")
                stderr = item.pop("stderr", "")
                item["stdout_preview"] = stdout[:1024]
                item["stderr_preview"] = stderr[:1024]
                item["has_output"] = bool(stdout or stderr)
                summaries.append(item)
            return summaries

    def cancel(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            current = self._jobs.get(job_id)
            if current is None:
                return None
            if current.status in TERMINAL_STATES:
                return asdict(current)
            event = self._cancel_events.get(job_id)
            if event is not None:
                event.set()
            updated = replace(current, status="cancelling")
            self._jobs[job_id] = updated
            return asdict(updated)


jobs = JobManager()
