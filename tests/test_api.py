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
