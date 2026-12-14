from __future__ import annotations

import io

import pytest

from agent.system import powershell


def test_rejects_empty_script():
    with pytest.raises(ValueError, match="must not be empty"):
        powershell.run_powershell("  ")


def test_rejects_script_over_limit():
    with pytest.raises(ValueError, match="64 KiB"):
        powershell.run_powershell("x" * 65537)


@pytest.mark.parametrize("timeout", [0, 1801])
def test_rejects_invalid_timeout(timeout):
    with pytest.raises(ValueError, match="Timeout"):
        powershell.run_powershell("Get-Date", timeout_seconds=timeout)


@pytest.mark.parametrize("limit", [1023, 1048577])
def test_rejects_invalid_output_limit(limit):
    with pytest.raises(ValueError, match="Output limit"):
        powershell.run_powershell("Get-Date", output_limit_bytes=limit)


def test_output_drain_caps_memory_and_reports_truncation():
    stream = io.BytesIO(b"abcdefghij")
    captured = {}
    powershell._drain_limited(stream, 4, captured)
    assert captured == {"data": b"abcd", "truncated": True}


def test_output_drain_keeps_full_output_when_under_limit():
    stream = io.BytesIO(b"abc")
    captured = {}
    powershell._drain_limited(stream, 3, captured)
    assert captured == {"data": b"abc", "truncated": False}


def test_runner_sends_script_over_stdin_without_shell(monkeypatch):
    monkeypatch.setattr(powershell, "_find_powershell", lambda: "pwsh.exe")
    captured = {}

    class FakeProcess:
        pid = 1234
        returncode = 0
        stdin = io.BytesIO()
        stdout = io.BytesIO(b"ok")
        stderr = io.BytesIO(b"")

        def __init__(self, command, **kwargs):
            captured["command"] = command
            captured.update(kwargs)

        def wait(self, timeout=None):
            captured["timeout"] = timeout
            return self.returncode

        def poll(self):
            if not captured.get("polled"):
                captured["polled"] = True
                return None
            return self.returncode

    monkeypatch.setattr(powershell.subprocess, "Popen", FakeProcess)
    result = powershell.run_powershell("Write-Output 'safe'", timeout_seconds=5)

    assert captured["shell"] is False
    assert captured["command"][-2:] == ["-Command", "-"]
    assert 0 < captured["timeout"] <= 0.2
    assert result.exit_code == 0
    assert result.stdout == "ok"
    assert result.timed_out is False
