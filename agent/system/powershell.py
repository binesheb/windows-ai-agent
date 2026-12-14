from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path


DEFAULT_TIMEOUT_SECONDS = 30
MAX_TIMEOUT_SECONDS = 120
DEFAULT_OUTPUT_LIMIT_BYTES = 256 * 1024
MAX_OUTPUT_LIMIT_BYTES = 1024 * 1024


@dataclass(frozen=True)
class PowerShellResult:
    executable: str
    exit_code: int
    stdout: str
    stderr: str
    duration_ms: int
    timed_out: bool
    output_truncated: bool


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
        subprocess.run(
            ["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=10,
        )
    else:
        process.kill()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def _read_limited(stream, limit: int) -> tuple[str, bool]:
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    stream.seek(0)
    data = stream.read(limit)
    return data.decode("utf-8", errors="replace"), size > limit


def run_powershell(
    script: str,
    *,
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    output_limit_bytes: int = DEFAULT_OUTPUT_LIMIT_BYTES,
) -> PowerShellResult:
    """Execute an explicitly approved PowerShell script with bounded resources.

    This function does not perform policy or approval checks; callers must do
    those immediately before invoking it. Script text is sent on stdin, never
    interpolated into the process argument string.
    """
    if not isinstance(script, str) or not script.strip():
        raise ValueError("PowerShell script must not be empty")
    if len(script.encode("utf-8")) > 65_536:
        raise ValueError("PowerShell script exceeds 64 KiB")
    if not 1 <= timeout_seconds <= MAX_TIMEOUT_SECONDS:
        raise ValueError("Timeout must be between 1 and 120 seconds")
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
    timed_out = False

    with tempfile.TemporaryFile() as stdout_file, tempfile.TemporaryFile() as stderr_file:
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=stdout_file,
            stderr=stderr_file,
            shell=False,
            close_fds=True,
        )
        try:
            process.communicate(
                input=script.encode("utf-8"),
                timeout=timeout_seconds,
            )
        except subprocess.TimeoutExpired:
            timed_out = True
            _terminate_process_tree(process)

        duration_ms = int((time.monotonic() - started) * 1000)
        stdout, stdout_truncated = _read_limited(stdout_file, output_limit_bytes)
        stderr, stderr_truncated = _read_limited(stderr_file, output_limit_bytes)

    return PowerShellResult(
        executable=Path(executable).name,
        exit_code=process.returncode if process.returncode is not None else -1,
        stdout=stdout,
        stderr=stderr,
        duration_ms=duration_ms,
        timed_out=timed_out,
        output_truncated=stdout_truncated or stderr_truncated,
    )
