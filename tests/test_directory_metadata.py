import stat
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from agent.system.filesystem import list_directory


def test_ordinary_entries_keep_sorted_metadata_and_limit(tmp_path):
    (tmp_path / "z.txt").write_bytes(b"abc")
    (tmp_path / "B").mkdir()
    (tmp_path / "a.txt").write_bytes(b"12345")
    result = list_directory(tmp_path, limit=2)
    assert [(entry["name"], entry["type"], entry["size_bytes"]) for entry in result] == [
        ("a.txt", "file", 5),
        ("B", "directory", None),
    ]


def test_listing_skips_link_and_reparse_entries_without_following_target():
    def entry(name, mode, attributes=0):
        return SimpleNamespace(
            name=name,
            lstat=Mock(return_value=SimpleNamespace(
                st_mode=mode, st_file_attributes=attributes, st_size=123,
            )),
            stat=Mock(side_effect=AssertionError("must not follow target")),
            is_dir=Mock(side_effect=AssertionError("must not follow target")),
            is_file=Mock(side_effect=AssertionError("must not follow target")),
        )

    symlink = entry("a-link", stat.S_IFLNK)
    junction = entry("b-junction", stat.S_IFDIR, stat.FILE_ATTRIBUTE_REPARSE_POINT)
    reparse_file = entry("c-reparse", stat.S_IFREG, stat.FILE_ATTRIBUTE_REPARSE_POINT)
    special = entry("d-special", stat.S_IFIFO)
    normal = entry("e-file", stat.S_IFREG)
    entries = [symlink, junction, reparse_file, special, normal]

    result = list_directory(SimpleNamespace(iterdir=lambda: iter(entries)), limit=1)
    assert len(result) == 1
    assert result[0]["name"] == "e-file"
    assert result[0]["size_bytes"] == 123
    for item in entries:
        item.lstat.assert_called_once()
        item.stat.assert_not_called()
        item.is_dir.assert_not_called()
        item.is_file.assert_not_called()


def test_real_workspace_symlink_does_not_expose_external_target(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    target = tmp_path / "outside.txt"
    target.write_bytes(b"synthetic external content")
    try:
        (workspace / "a-link.txt").symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not permitted on this runner.")
    (workspace / "b-normal.txt").write_bytes(b"ok")
    entries = list_directory(workspace)
    assert [entry["name"] for entry in entries] == ["b-normal.txt"]
    assert entries[0]["size_bytes"] == 2
