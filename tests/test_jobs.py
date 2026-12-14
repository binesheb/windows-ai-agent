from __future__ import annotations

import threading
import time

import pytest

from agent.core import jobs as jobs_module
from agent.system.powershell import PowerShellResult


def _wait_for_terminal(manager, job_id, timeout=3):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        record = manager.get(job_id)
        if record and record["status"] in jobs_module.TERMINAL_STATES:
            return record
        time.sleep(0.01)
    raise AssertionError("Job did not reach a terminal state")


def test_job_completes_and_returns_bounded_result(monkeypatch, tmp_path):
    finished = threading.Event()

    def fake_runner(script, **kwargs):
        assert script == "pytest -q"
        assert kwargs["working_directory"] == tmp_path
        finished.set()
        return PowerShellResult("pwsh.exe", 0, "2 passed", "", 15, False, False)

    monkeypatch.setattr(jobs_module, "run_powershell", fake_runner)
    manager = jobs_module.JobManager(max_concurrent=1, max_jobs=5)
    queued = manager.start(
        "pytest -q",
        str(tmp_path),
        allowed_roots=[str(tmp_path)],
        timeout_seconds=60,
        output_limit_bytes=4096,
    )

    assert queued.status == "queued"
    assert finished.wait(2)
    record = _wait_for_terminal(manager, queued.job_id)
    assert record["status"] == "completed"
    assert record["stdout"] == "2 passed"
    assert len(record["command_sha256"]) == 64
    summary = manager.list(1)[0]
    assert "stdout" not in summary
    assert summary["stdout_preview"] == "2 passed"
    assert summary["has_output"] is True


def test_job_cancellation_is_reported(monkeypatch, tmp_path):
    started = threading.Event()
    finished = threading.Event()

    def fake_runner(script, **kwargs):
        started.set()
        event = kwargs["cancel_event"]
        event.wait(2)
        cancelled = event.is_set()
        finished.set()
        return PowerShellResult("pwsh.exe", -1, "", "", 20, False, False, cancelled)

    monkeypatch.setattr(jobs_module, "run_powershell", fake_runner)
    manager = jobs_module.JobManager(max_concurrent=1, max_jobs=5)
    queued = manager.start(
        "Start-Sleep 60",
        str(tmp_path),
        allowed_roots=[str(tmp_path)],
    )

    assert started.wait(2)
    cancelling = manager.cancel(queued.job_id)
    assert cancelling["status"] == "cancelling"
    assert finished.wait(2)
    record = _wait_for_terminal(manager, queued.job_id)
    assert record["status"] == "cancelled"
    assert record["cancelled"] is True


def test_job_rejects_working_directory_outside_workspace(tmp_path):
    allowed = tmp_path / "allowed"
    outside = tmp_path / "outside"
    allowed.mkdir()
    outside.mkdir()
    manager = jobs_module.JobManager()

    with pytest.raises(PermissionError):
        manager.start(
            "pytest -q",
            str(outside),
            allowed_roots=[str(allowed)],
        )


@pytest.mark.parametrize("timeout", [0, 1801])
def test_job_rejects_invalid_timeout(tmp_path, timeout):
    manager = jobs_module.JobManager()
    with pytest.raises(ValueError, match="Timeout"):
        manager.start(
            "pytest -q",
            str(tmp_path),
            allowed_roots=[str(tmp_path)],
            timeout_seconds=timeout,
        )


def test_job_list_is_bounded(tmp_path):
    manager = jobs_module.JobManager()
    with pytest.raises(ValueError, match="limit"):
        manager.list(51)
