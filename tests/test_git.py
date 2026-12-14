from __future__ import annotations

import shutil
import subprocess

import pytest

from agent.system.git import run_git_operation


pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="Git is not installed")


def _init_repo(path):
    subprocess.run(["git", "init"], cwd=path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "BNSh Test"], cwd=path, check=True)
    subprocess.run(["git", "config", "user.email", "bnsh-test@example.invalid"], cwd=path, check=True)


def test_git_status_and_add_inside_workspace(tmp_path):
    _init_repo(tmp_path)
    (tmp_path / "sample.txt").write_text("hello", encoding="utf-8")

    status = run_git_operation(str(tmp_path), "status", allowed_roots=[str(tmp_path)])
    assert status["exit_code"] == 0
    assert "sample.txt" in status["stdout"]

    added = run_git_operation(
        str(tmp_path), "add", allowed_roots=[str(tmp_path)], paths=["sample.txt"]
    )
    assert added["exit_code"] == 0

    status_after = run_git_operation(str(tmp_path), "status", allowed_roots=[str(tmp_path)])
    assert "A " in status_after["stdout"] or "A " in status_after["stdout"].replace(" ", "")


def test_git_rejects_repository_outside_workspace(tmp_path):
    allowed = tmp_path / "allowed"
    outside = tmp_path / "outside"
    allowed.mkdir()
    outside.mkdir()
    _init_repo(outside)

    with pytest.raises(PermissionError):
        run_git_operation(str(outside), "status", allowed_roots=[str(allowed)])


def test_git_rejects_path_traversal(tmp_path):
    _init_repo(tmp_path)
    with pytest.raises(ValueError, match="relative paths"):
        run_git_operation(
            str(tmp_path), "add", allowed_roots=[str(tmp_path)], paths=["../outside.txt"]
        )


def test_git_rejects_unlisted_operation(tmp_path):
    _init_repo(tmp_path)
    with pytest.raises(ValueError, match="not supported"):
        run_git_operation(
            str(tmp_path), "push", allowed_roots=[str(tmp_path)]
        )


def test_git_commit_inside_workspace(tmp_path):
    _init_repo(tmp_path)
    (tmp_path / "sample.txt").write_text("hello", encoding="utf-8")
    run_git_operation(str(tmp_path), "add", allowed_roots=[str(tmp_path)], paths=["sample.txt"])
    result = run_git_operation(
        str(tmp_path), "commit", allowed_roots=[str(tmp_path)], message="Initial test commit"
    )
    assert result["exit_code"] == 0
    assert "Initial test commit" in result["stdout"]


def test_git_rejects_worktree_with_metadata_outside_workspace(tmp_path):
    allowed = tmp_path / "allowed"
    external = tmp_path / "external"
    allowed.mkdir()
    external.mkdir()
    _init_repo(external)
    (external / "base.txt").write_text("base", encoding="utf-8")
    subprocess.run(["git", "add", "base.txt"], cwd=external, check=True)
    subprocess.run(["git", "commit", "-m", "base"], cwd=external, check=True, capture_output=True)
    worktree = allowed / "worktree"
    subprocess.run(
        ["git", "worktree", "add", str(worktree), "-b", "test-worktree"],
        cwd=external,
        check=True,
        capture_output=True,
    )

    with pytest.raises(PermissionError, match="metadata directory"):
        run_git_operation(
            str(worktree),
            "status",
            allowed_roots=[str(allowed)],
        )
