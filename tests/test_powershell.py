from __future__ import annotations

import io
import os
import subprocess

import pytest

from agent.system import powershell


def test_rejects_empty_script():
    with pytest.raises(ValueError, match="must not be empty"):
        powershell.run_powershell("  ")


def test_rejects_script_over_limit():
    with pytest.raises(ValueError, match="64 KiB"):
        powershell.run_powershell("x" * 65537)


@pytest.mark.parametrize("timeout", [0, 121])
def test_rejects_invalid_timeout(timeout):
    with pytest.raises(ValueError, match="Timeout"):
        powershell.run_powershell("Get-Date", timeout_seconds=timeout)


@pytest.mark.parametrize("limit", [1023, 1048577])
def test_rejects_invalid_output_limit(limit):
    with pytest.raises(ValueError, match="Output limit"):
        powershell.run_powershell("Get-Date", output_limit_bytes=limit)


def test_read_limited_reports_truncation():
    stream = io.BytesIO(b"abcdef")
    text, truncated = powershell._read_limited(stream, 3)
    assert text == "abc"
    assert truncated is True


def test_read_limited_does_not_report_truncation_when_within_limit():
    stream = io.BytesIO(b"abc")
    text, truncated = powershell._read_limited(stream, 3)
    assert text == "abc"
    assert truncated is False


def test_runner_sends_script_over_stdin_without_shell(monkeypatch):
    monkeypatch.setattr(powershell, "_find_powershell", lambda: "pwsh.exe")
    captured = {}

    class FakeProcess:
        pid = 1234
        returncode = 0

        def __init__(self, command, **kwargs):
            captured["command"] = command
            captured.update(kwargs)

        def communicate(self, input=None, timeout=None):
            captured["input"] = input
            captured["timeout"] = timeout

        def poll(self):
            return self.returncode

    monkeypatch.setattr(powershell.subprocess, "Popen", FakeProcess)
    result = powershell.run_powershell("Write-Output 'safe'", timeout_seconds=5)

    assert captured["shell"] is False
    assert captured["command"][-2:] == ["-Command", "-"]
    assert captured["input"] == b"Write-Output 'safe'"
    assert result.exit_code == 0
    assert result.timed_out is False
