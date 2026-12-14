from __future__ import annotations

import os
import shutil
import signal
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO


DEFAULT_TIMEOUT_SECONDS = 30
MAX_TIMEOUT_SECONDS = 1800
DEFAULT_OUTPUT_LIMIT_BYTES = 256 * 1024
MAX_OUTPUT_LIMIT_BYTES = 1024 * 1024
READ_CHUNK_BYTES = 8192


@dataclass(frozen=True)
class PowerShellResult:
    executable: str
    exit_code: int
    stdout: str
    stderr: str
    duration_ms: int
    timed_out: bool
    output_truncated: bool
    cancelled: bool = False


def _find_powershell() -> str:
    for candidate in ("pwsh.exe", "pwsh", "powershell.exe", "powershell"):
        resolved = shutil.which(candidate)
        if resolved:
            return resolved
    raise RuntimeError("PowerShell was not found; install PowerShell 7 or Windows PowerShell")


def _terminate_process_tree(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=10,
            )
        except (OSError, subprocess.TimeoutExpired):
            process.kill()
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        except OSError:
            process.kill()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def _drain_limited(stream: BinaryIO, limit: int, output: dict[str, object]) -> None:
    captured = bytearray()
    truncated = False
    while True:
        chunk = stream.read(READ_CHUNK_BYTES)
        if not chunk:
            break
        remaining = limit - len(captured)
        if remaining > 0:
            captured.extend(chunk[:remaining])
        if len(chunk) > remaining:
            truncated = True
    output["data"] = bytes(captured)
    output["truncated"] = truncated


def run_powershell(
    script: str,
    *,
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    output_limit_bytes: int = DEFAULT_OUTPUT_LIMIT_BYTES,
    working_directory: str | Path | None = None,
    cancel_event: threading.Event | None = None,
) -> PowerShellResult:
    """Execute an explicitly approved PowerShell script with bounded resources.

    This function does not perform policy or approval checks; callers must do
    those immediately before invoking it. Script text is sent on stdin, never
    interpolated into the process argument string. Output readers retain at
    most output_limit_bytes per stream while draining excess bytes.
    """
    if not isinstance(script, str) or not script.strip():
        raise ValueError("PowerShell script must not be empty")
    if len(script.encode("utf-8")) > 65_536:
        raise ValueError("PowerShell script exceeds 64 KiB")
    if not 1 <= timeout_seconds <= MAX_TIMEOUT_SECONDS:
        raise ValueError("Timeout must be between 1 and 1800 seconds")
    if not 1024 <= output_limit_bytes <= MAX_OUTPUT_LIMIT_BYTES:
        raise ValueError("Output limit must be between 1 KiB and 1 MiB")

    executable = _find_powershell()
    command = [
        executable,
        "-NoLogo",
        "-NoProfile",
        "-NonInteractive",
        "-ExecutionPolicy",
        "Bypass",
        "-Command",
        "-",
    ]
    started = time.monotonic()
    stdout_capture: dict[str, object] = {}
    stderr_capture: dict[str, object] = {}
    process = subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        shell=False,
        cwd=str(working_directory) if working_directory is not None else None,
        close_fds=True,
        start_new_session=(os.name != "nt"),
    )
    assert process.stdout is not None
    assert process.stderr is not None
    stdout_thread = threading.Thread(
        target=_drain_limited,
        args=(process.stdout, output_limit_bytes, stdout_capture),
        daemon=True,
    )
    stderr_thread = threading.Thread(
        target=_drain_limited,
        args=(process.stderr, output_limit_bytes, stderr_capture),
        daemon=True,
    )
    stdout_thread.start()
    stderr_thread.start()

    timed_out = False
    cancelled = False
    try:
        assert process.stdin is not None
        try:
            process.stdin.write(script.encode("utf-8"))
            process.stdin.close()
        except BrokenPipeError:
            pass
        deadline = started + timeout_seconds
        while process.poll() is None:
            if cancel_event is not None and cancel_event.is_set():
                cancelled = True
                _terminate_process_tree(process)
                break
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                timed_out = True
                _terminate_process_tree(process)
                break
            try:
                process.wait(timeout=min(0.2, remaining))
            except subprocess.TimeoutExpired:
                continue

    stdout_thread.join(timeout=5)
    stderr_thread.join(timeout=5)
    if stdout_thread.is_alive() or stderr_thread.is_alive():
        _terminate_process_tree(process)
        raise RuntimeError("PowerShell output streams did not close after process termination")

    duration_ms = int((time.monotonic() - started) * 1000)
    stdout = bytes(stdout_capture.get("data", b"")).decode("utf-8", errors="replace")
    stderr = bytes(stderr_capture.get("data", b"")).decode("utf-8", errors="replace")
    return PowerShellResult(
        executable=Path(executable).name,
        exit_code=process.returncode if process.returncode is not None else -1,
        stdout=stdout,
        stderr=stderr,
        duration_ms=duration_ms,
        timed_out=timed_out,
        output_truncated=bool(stdout_capture.get("truncated")) or bool(stderr_capture.get("truncated")),
        cancelled=cancelled,
    )
