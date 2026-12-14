from fastapi.testclient import TestClient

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
