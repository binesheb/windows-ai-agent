from fastapi.testclient import TestClient

import agent.main as agent_main
from agent.core.policy import Decision

from agent.core.auth import get_or_create_token
from agent.main import app

client = TestClient(app)
AUTH_HEADERS = {"X-Agent-Token": get_or_create_token()}


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_system_inventory():
    response = client.get("/system", headers=AUTH_HEADERS)
    assert response.status_code == 200
    assert "computer" in response.json()
    assert "cpu" in response.json()


def test_unknown_capability_is_denied():
    response = client.get(
        "/capabilities/arbitrary_command_execution", headers=AUTH_HEADERS
    )
    assert response.status_code == 200
    assert response.json()["allowed"] is False


def test_powershell_execution_is_disabled_by_default():
    response = client.post(
        "/powershell/execute",
        headers=AUTH_HEADERS,
        json={
            "approval_id": "apr_not_a_real_approval",
            "command": "Get-Date",
            "timeout_seconds": 10,
            "output_limit_bytes": 4096,
        },
    )
    assert response.status_code == 403


def test_filesystem_write_is_disabled_by_default():
    response = client.post(
        "/filesystem/write",
        headers=AUTH_HEADERS,
        json={"path": "should-not-exist.txt", "content": "blocked"},
    )
    assert response.status_code == 403


def test_filesystem_write_requires_write_workspace(monkeypatch):
    original_evaluate = agent_main.policy.evaluate
    monkeypatch.setattr(
        agent_main.policy,
        "evaluate",
        lambda capability: Decision(True, False, "enabled")
        if capability == "filesystem_write"
        else original_evaluate(capability),
    )
    monkeypatch.setattr(agent_main, "filesystem_write_settings", lambda: ([], 1024))

    response = client.post(
        "/filesystem/write",
        headers=AUTH_HEADERS,
        json={"path": "blocked.txt", "content": "no workspace"},
    )
    assert response.status_code == 403
    assert "No workspace" in response.json()["detail"]


def test_filesystem_write_succeeds_inside_explicit_workspace(monkeypatch, tmp_path):
    original_evaluate = agent_main.policy.evaluate
    monkeypatch.setattr(
        agent_main.policy,
        "evaluate",
        lambda capability: Decision(True, False, "enabled")
        if capability == "filesystem_write"
        else original_evaluate(capability),
    )
    monkeypatch.setattr(
        agent_main,
        "filesystem_write_settings",
        lambda: ([str(tmp_path)], 1024),
    )
    target = tmp_path / "created.txt"

    response = client.post(
        "/filesystem/write",
        headers=AUTH_HEADERS,
        json={"path": str(target), "content": "written by test"},
    )

    assert response.status_code == 200
    assert target.read_text(encoding="utf-8") == "written by test"
    assert response.json()["size_bytes"] == len("written by test")


def test_powershell_execution_consumes_exact_approval_once(monkeypatch):
    from agent.system.powershell import PowerShellResult
    from agent.core.policy import Risk
    from agent.core.approval import ApprovalManager

    original_evaluate = agent_main.policy.evaluate
    monkeypatch.setattr(
        agent_main.policy,
        "evaluate",
        lambda capability: Decision(True, True, "enabled", Risk.DANGEROUS)
        if capability == "powershell"
        else original_evaluate(capability),
    )

    action = {
        "command": "Write-Output 'approved'",
        "timeout_seconds": 10,
        "output_limit_bytes": 4096,
    }
    created = client.post(
        "/approvals",
        headers=AUTH_HEADERS,
        json={
            "capability": "powershell",
            "reason": "Test approved script",
            "action": action,
        },
    )
    assert created.status_code == 201
    approval_id = created.json()["request_id"]

    decided = client.post(
        f"/approvals/{approval_id}/decision",
        headers=AUTH_HEADERS,
        json={"decision": "approved"},
    )
    assert decided.status_code == 200

    calls = []
    monkeypatch.setattr(
        "agent.system.powershell.run_powershell",
        lambda command, **kwargs: calls.append((command, kwargs))
        or PowerShellResult("pwsh.exe", 0, "approved", "", 12, False, False),
    )

    executed = client.post(
        "/powershell/execute",
        headers=AUTH_HEADERS,
        json={"approval_id": approval_id, **action},
    )
    assert executed.status_code == 200
    assert executed.json()["approval_status"] == "consumed"
    assert executed.json()["stdout"] == "approved"
    assert len(calls) == 1

    replay = client.post(
        "/powershell/execute",
        headers=AUTH_HEADERS,
        json={"approval_id": approval_id, **action},
    )
    assert replay.status_code == 409
    assert len(calls) == 1


def test_powershell_rejects_changed_action_after_approval(monkeypatch):
    from agent.core.policy import Risk

    original_evaluate = agent_main.policy.evaluate
    monkeypatch.setattr(
        agent_main.policy,
        "evaluate",
        lambda capability: Decision(True, True, "enabled", Risk.DANGEROUS)
        if capability == "powershell"
        else original_evaluate(capability),
    )
    action = {
        "command": "Get-Date",
        "timeout_seconds": 10,
        "output_limit_bytes": 4096,
    }
    created = client.post(
        "/approvals",
        headers=AUTH_HEADERS,
        json={"capability": "powershell", "reason": "Test mismatch", "action": action},
    )
    approval_id = created.json()["request_id"]
    client.post(
        f"/approvals/{approval_id}/decision",
        headers=AUTH_HEADERS,
        json={"decision": "approved"},
    )

    changed = client.post(
        "/powershell/execute",
        headers=AUTH_HEADERS,
        json={
            "approval_id": approval_id,
            "command": "Remove-Item important.txt",
            "timeout_seconds": 10,
            "output_limit_bytes": 4096,
        },
    )
    assert changed.status_code == 409


def test_git_operations_are_disabled_by_default():
    response = client.post(
        "/git/operation",
        headers=AUTH_HEADERS,
        json={"repository_path": ".", "operation": "status"},
    )
    assert response.status_code == 403


def test_long_running_jobs_are_disabled_by_default():
    response = client.post(
        "/jobs/powershell",
        headers=AUTH_HEADERS,
        json={
            "approval_id": "apr_not_a_real_approval",
            "command": "Get-Date",
            "working_directory": ".",
            "timeout_seconds": 600,
            "output_limit_bytes": 4096,
        },
    )
    assert response.status_code == 403


def test_build_job_api_consumes_exact_approval_and_queues(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from agent.core.policy import Risk

    original_evaluate = agent_main.policy.evaluate
    monkeypatch.setattr(
        agent_main.policy,
        "evaluate",
        lambda capability: Decision(True, True, "enabled", Risk.DANGEROUS)
        if capability == "powershell"
        else original_evaluate(capability),
    )
    monkeypatch.setattr(
        agent_main,
        "filesystem_write_settings",
        lambda: ([str(tmp_path)], 1048576),
    )

    action = {
        "command": "dotnet test",
        "working_directory": str(tmp_path),
        "timeout_seconds": 900,
        "output_limit_bytes": 8192,
    }
    created = client.post(
        "/approvals",
        headers=AUTH_HEADERS,
        json={
            "capability": "powershell",
            "reason": "Test build job",
            "action": action,
        },
    )
    assert created.status_code == 201
    approval_id = created.json()["request_id"]
    decided = client.post(
        f"/approvals/{approval_id}/decision",
        headers=AUTH_HEADERS,
        json={"decision": "approved"},
    )
    assert decided.status_code == 200

    captured = {}
    monkeypatch.setattr(
        agent_main.job_manager,
        "start",
        lambda command, working_directory, **kwargs: captured.update(
            {"command": command, "working_directory": working_directory, **kwargs}
        )
        or SimpleNamespace(
            job_id="job_test123456",
            status="queued",
            working_directory=str(tmp_path),
            timeout_seconds=900,
            output_limit_bytes=8192,
            command_sha256="a" * 64,
        ),
    )
    response = client.post(
        "/jobs/powershell",
        headers=AUTH_HEADERS,
        json={"approval_id": approval_id, **action},
    )

    assert response.status_code == 202
    assert response.json()["job_id"] == "job_test123456"
    assert captured == {
        "command": "dotnet test",
        "working_directory": str(tmp_path),
        "allowed_roots": [str(tmp_path)],
        "timeout_seconds": 900,
        "output_limit_bytes": 8192,
    }
