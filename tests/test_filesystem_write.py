from pathlib import Path

import pytest

from agent.system.filesystem import write_text_file


def test_write_creates_new_file_atomically(tmp_path: Path):
    target = tmp_path / "new.txt"
    result = write_text_file(target, "hello")

    assert target.read_text(encoding="utf-8") == "hello"
    assert result["status"] == "created_or_updated"
    assert result["size_bytes"] == 5
    assert len(result["sha256"]) == 64
    assert not list(tmp_path.glob("*.tmp"))


def test_write_replaces_existing_file(tmp_path: Path):
    target = tmp_path / "existing.txt"
    target.write_text("old", encoding="utf-8")

    result = write_text_file(target, "new")

    assert target.read_text(encoding="utf-8") == "new"
    assert result["size_bytes"] == 3


def test_write_rejects_content_over_limit(tmp_path: Path):
    with pytest.raises(ValueError, match="write limit"):
        write_text_file(tmp_path / "too-large.txt", "12345", max_bytes=4)


def test_write_rejects_missing_parent_directory(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="Parent directory"):
        write_text_file(tmp_path / "missing" / "file.txt", "content")


def test_write_rejects_directory_target(tmp_path: Path):
    with pytest.raises(IsADirectoryError):
        write_text_file(tmp_path, "content")
