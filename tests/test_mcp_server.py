import pytest

import agent.mcp_server as server


def test_list_directory_uses_filesystem_helper_and_caps_limit(tmp_path, monkeypatch):
    (tmp_path / "sample.txt").write_text("hello", encoding="utf-8")
    calls = []
    monkeypatch.setattr(server, "_require", lambda capability: None)
    monkeypatch.setattr(server, "filesystem_settings", lambda: ([str(tmp_path)], 1024, 2))
    monkeypatch.setattr(
        server,
        "list_directory_entries",
        lambda path, limit: calls.append((path, limit)) or [{"name": "sample.txt"}],
    )

    result = server._list_directory(str(tmp_path), 99)

    assert result["count"] == 1
    assert result["entries"] == [{"name": "sample.txt"}]
    assert calls == [(tmp_path, 2)]


def test_list_directory_rejects_path_outside_workspace(tmp_path, monkeypatch):
    allowed = tmp_path / "allowed"
    outside = tmp_path / "outside"
    allowed.mkdir()
    outside.mkdir()
    monkeypatch.setattr(server, "_require", lambda capability: None)
    monkeypatch.setattr(server, "filesystem_settings", lambda: ([str(allowed)], 1024, 20))
    monkeypatch.setattr(
        server,
        "list_directory_entries",
        lambda *args: pytest.fail("filesystem listing must not run for denied paths"),
    )

    with pytest.raises(PermissionError):
        server._list_directory(str(outside), 10)


def test_request_powershell_approval_sends_exact_action(monkeypatch):
    captured = {}
    monkeypatch.setattr(server, "_require", lambda capability: None)

    def fake_api(method, path, *, payload=None):
        captured.update({"method": method, "path": path, "payload": payload})
        return {
            "request_id": "apr_test123456",
            "status": "pending",
            "expires_at": "2030-01-01T00:00:00+00:00",
        }

    monkeypatch.setattr(server, "_agent_api", fake_api)
    result = server.request_powershell_approval("Get-Date", 10, 4096)

    assert captured["method"] == "POST"
    assert captured["path"] == "/approvals"
    assert captured["payload"]["capability"] == "powershell"
    assert captured["payload"]["action"] == {
        "command": "Get-Date",
        "timeout_seconds": 10,
        "output_limit_bytes": 4096,
    }
    assert result["approval_id"] == "apr_test123456"


def test_request_powershell_approval_rejects_invalid_limits(monkeypatch):
    monkeypatch.setattr(server, "_require", lambda capability: None)
    with pytest.raises(ValueError, match="Timeout"):
        server.request_powershell_approval("Get-Date", 0, 4096)


def test_execute_approved_powershell_forwards_exact_action(monkeypatch):
    monkeypatch.setattr(server, "_require", lambda capability: None)
    captured = {}

    def fake_api(method, path, *, payload=None):
        captured.update({"method": method, "path": path, "payload": payload})
        return {"exit_code": 0, "stdout": "ok"}

    monkeypatch.setattr(server, "_agent_api", fake_api)
    result = server.execute_approved_powershell("apr_test123456", "Get-Date", 10, 4096)

    assert result["exit_code"] == 0
    assert captured["method"] == "POST"
    assert captured["path"] == "/powershell/execute"
    assert captured["payload"] == {
        "approval_id": "apr_test123456",
        "command": "Get-Date",
        "timeout_seconds": 10,
        "output_limit_bytes": 4096,
    }


def test_write_file_forwards_to_policy_checked_api(monkeypatch):
    monkeypatch.setattr(server, "_require", lambda capability: None)
    captured = {}

    def fake_api(method, path, *, payload=None):
        captured.update({"method": method, "path": path, "payload": payload})
        return {"status": "created_or_updated", "size_bytes": 5}

    monkeypatch.setattr(server, "_agent_api", fake_api)
    result = server.write_file("project/readme.txt", "hello")

    assert result["size_bytes"] == 5
    assert captured == {
        "method": "POST",
        "path": "/filesystem/write",
        "payload": {"path": "project/readme.txt", "content": "hello"},
    }


def test_write_file_rejects_content_over_limit(monkeypatch):
    monkeypatch.setattr(server, "_require", lambda capability: None)
    with pytest.raises(ValueError, match="1 MiB"):
        server.write_file("project/large.txt", "x" * 1048577)


def test_request_build_job_approval_binds_directory_and_limits(monkeypatch):
    monkeypatch.setattr(server, "_require", lambda capability: None)
    captured = {}

    def fake_api(method, path, *, payload=None):
        captured.update({"method": method, "path": path, "payload": payload})
        return {
            "request_id": "apr_build123456",
            "status": "pending",
            "expires_at": "2030-01-01T00:00:00+00:00",
        }

    monkeypatch.setattr(server, "_agent_api", fake_api)
    result = server.request_build_job_approval("pytest -q", "C:/work/project", 900, 8192)

    assert result["approval_id"] == "apr_build123456"
    assert captured["path"] == "/approvals"
    assert captured["payload"]["action"] == {
        "command": "pytest -q",
        "working_directory": "C:/work/project",
        "timeout_seconds": 900,
        "output_limit_bytes": 8192,
    }


def test_start_approved_build_job_forwards_exact_action(monkeypatch):
    monkeypatch.setattr(server, "_require", lambda capability: None)
    captured = {}

    def fake_api(method, path, *, payload=None):
        captured.update({"method": method, "path": path, "payload": payload})
        return {"job_id": "job_123", "status": "queued"}

    monkeypatch.setattr(server, "_agent_api", fake_api)
    result = server.start_approved_build_job(
        "apr_build123456", "pytest -q", "C:/work/project", 900, 8192
    )

    assert result["job_id"] == "job_123"
    assert captured["path"] == "/jobs/powershell"
    assert captured["payload"] == {
        "approval_id": "apr_build123456",
        "command": "pytest -q",
        "working_directory": "C:/work/project",
        "timeout_seconds": 900,
        "output_limit_bytes": 8192,
    }


def test_get_and_cancel_job_use_local_api(monkeypatch):
    monkeypatch.setattr(server, "_require", lambda capability: None)
    calls = []

    def fake_api(method, path, *, payload=None):
        calls.append((method, path))
        return {"job_id": "job_123", "status": "running"}

    monkeypatch.setattr(server, "_agent_api", fake_api)
    server.get_job("job_123")
    server.cancel_job("job_123")

    assert calls == [("GET", "/jobs/job_123"), ("POST", "/jobs/job_123/cancel")]


def test_mcp_token_is_bound_to_exact_streamable_http_resource(monkeypatch):
    import asyncio

    monkeypatch.setattr(server, "token_matches", lambda candidate: candidate == "test-token")
    token = asyncio.run(server.LocalAgentTokenVerifier().verify_token("test-token"))

    assert token is not None
    assert token.resource == server.MCP_RESOURCE_URL
    assert server.MCP_RESOURCE_URL == "http://127.0.0.1:8766/mcp"


def test_selected_transport_supports_stdio_and_http(monkeypatch):
    monkeypatch.setenv("BNSH_MCP_TRANSPORT", "stdio")
    assert server.selected_transport() == "stdio"
    monkeypatch.setenv("BNSH_MCP_TRANSPORT", "streamable-http")
    assert server.selected_transport() == "streamable-http"


def test_selected_transport_rejects_unknown_value(monkeypatch):
    monkeypatch.setenv("BNSH_MCP_TRANSPORT", "telnet")
    with pytest.raises(ValueError, match="BNSH_MCP_TRANSPORT"):
        server.selected_transport()
