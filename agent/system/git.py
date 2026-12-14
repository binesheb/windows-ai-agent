from __future__ import annotations

import os
import shutil
import signal
import subprocess
import threading
import time
from pathlib import Path, PurePath
from typing import Any

from agent.core.paths import evaluate_path
from agent.system.powershell import _drain_limited, _terminate_process_tree


MAX_GIT_OUTPUT_BYTES = 256 * 1024
GIT_TIMEOUT_SECONDS = 30


def _git_executable() -> str:
    for candidate in ("git.exe", "git"):
        resolved = shutil.which(candidate)
        if resolved:
            return resolved
    raise RuntimeError("Git was not found; install Git for Windows")


def _run_git(cwd: Path, arguments: list[str]) -> dict[str, Any]:
    command = [_git_executable(), *arguments]
    started = time.monotonic()
    process = subprocess.Popen(
        command,
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        shell=False,
        close_fds=True,
        start_new_session=(os.name != "nt"),
    )
    assert process.stdout is not None and process.stderr is not None
    stdout_capture: dict[str, object] = {}
    stderr_capture: dict[str, object] = {}
    out_thread = threading.Thread(
        target=_drain_limited,
        args=(process.stdout, MAX_GIT_OUTPUT_BYTES, stdout_capture),
        daemon=True,
    )
    err_thread = threading.Thread(
        target=_drain_limited,
        args=(process.stderr, MAX_GIT_OUTPUT_BYTES, stderr_capture),
        daemon=True,
    )
    out_thread.start()
    err_thread.start()
    timed_out = False
    try:
        process.wait(timeout=GIT_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        timed_out = True
        _terminate_process_tree(process)
    out_thread.join(timeout=5)
    err_thread.join(timeout=5)
    if out_thread.is_alive() or err_thread.is_alive():
        _terminate_process_tree(process)
        raise RuntimeError("Git output streams did not close")
    return {
        "exit_code": process.returncode if process.returncode is not None else -1,
        "stdout": bytes(stdout_capture.get("data", b"")).decode("utf-8", errors="replace"),
        "stderr": bytes(stderr_capture.get("data", b"")).decode("utf-8", errors="replace"),
        "timed_out": timed_out,
        "output_truncated": bool(stdout_capture.get("truncated")) or bool(stderr_capture.get("truncated")),
        "duration_ms": int((time.monotonic() - started) * 1000),
    }


def run_git_operation(
    repository_path: str,
    operation: str,
    *,
    allowed_roots: list[str],
    paths: list[str] | None = None,
    message: str = "",
) -> dict[str, Any]:
    """Run one allowlisted Git operation in an explicitly writable workspace."""
    allowed_operations = {"status", "diff", "log", "branch", "add", "commit"}
    if operation not in allowed_operations:
        raise ValueError("Git operation is not supported")
    repo_decision = evaluate_path(repository_path, allowed_roots)
    if not repo_decision.allowed:
        raise PermissionError(repo_decision.reason)
    repo = Path(repo_decision.normalized)
    if not repo.is_dir():
        raise ValueError("Repository path is not a directory")

    root_result = _run_git(repo, ["rev-parse", "--show-toplevel"])
    if root_result["exit_code"] != 0 or not root_result["stdout"].strip():
        raise ValueError("Path is not inside a Git working tree")
    git_root = Path(root_result["stdout"].strip()).resolve()
    root_decision = evaluate_path(str(git_root), allowed_roots)
    if not root_decision.allowed:
        raise PermissionError("Git repository root is outside configured write workspaces")

    # Linked worktrees can keep their actual Git metadata in a different
    # directory. Validate both locations before allowing mutations.
    for metadata_flag in ("--absolute-git-dir", "--git-common-dir"):
        metadata_result = _run_git(repo, ["rev-parse", metadata_flag])
        if metadata_result["exit_code"] != 0 or not metadata_result["stdout"].strip():
            raise ValueError("Unable to resolve Git metadata directory")
        metadata_path = Path(metadata_result["stdout"].strip())
        if not metadata_path.is_absolute():
            metadata_path = (repo / metadata_path).resolve()
        metadata_decision = evaluate_path(str(metadata_path), allowed_roots)
        if not metadata_decision.allowed:
            raise PermissionError("Git metadata directory is outside configured write workspaces")

    if operation == "status":
        arguments = ["status", "--short", "--branch"]
    elif operation == "diff":
        arguments = ["diff", "--no-ext-diff", "--stat"]
    elif operation == "log":
        arguments = ["log", "-10", "--oneline", "--decorate"]
    elif operation == "branch":
        arguments = ["branch", "--show-current"]
    elif operation == "add":
        selected = paths or []
        if not selected or len(selected) > 100:
            raise ValueError("Git add requires between 1 and 100 relative paths")
        for item in selected:
            parts = PurePath(item).parts
            if (
                not item
                or item.startswith(":")
                or PurePath(item).is_absolute()
                or ".." in parts
                or "\x00" in item
            ):
                raise ValueError("Git add paths must be safe relative paths inside the repository")
        arguments = ["add", "--", *selected]
    else:
        if not message.strip() or len(message) > 500:
            raise ValueError("Git commit message must contain 1 to 500 characters")
        arguments = ["commit", "-m", message]

    result = _run_git(git_root, arguments)
    return {"operation": operation, "repository": str(git_root), **result}
