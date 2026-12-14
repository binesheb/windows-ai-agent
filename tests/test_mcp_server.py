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
