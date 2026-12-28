from agent import mcp_server


def test_mcp_list_directory_calls_the_filesystem_helper(monkeypatch, tmp_path):
    (tmp_path / "example.txt").write_text("hello", encoding="utf-8")
    monkeypatch.setattr(mcp_server, "_require", lambda capability: None)
    monkeypatch.setattr(mcp_server, "filesystem_settings", lambda: ([str(tmp_path)], 1024, 10))
    result = mcp_server.list_directory(str(tmp_path), limit=1)
    assert result["count"] == 1
    assert result["entries"][0]["name"] == "example.txt"
