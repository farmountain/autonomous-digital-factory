"""W7-D3 — isolated git-worktree workspaces."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from adf.tenants.workspace import (
    WorkspaceError,
    WorkspaceManager,
    WorkspaceSpec,
)


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example"], cwd=root, check=True
    )
    subprocess.run(["git", "config", "user.name", "test"], cwd=root, check=True)
    (root / "src").mkdir()
    (root / "src" / "app.py").write_text("print('hi')\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=root, check=True)
    return root


def spec(workspace_id: str = "ws-1", tenant_id: str = "tenant-a") -> WorkspaceSpec:
    return WorkspaceSpec(
        workspace_id=workspace_id,
        tenant_id=tenant_id,
        project_id="proj-1",
    )


def test_create_isolated_worktree_at_the_pinned_ref(repo, tmp_path):
    manager = WorkspaceManager(repo, tmp_path / "ws")
    workspace = manager.create(spec())
    head = subprocess.run(
        ["git", "-C", str(workspace.path), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    repo_head = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert head == repo_head
    assert str(workspace.path).startswith(str((tmp_path / "ws").resolve()))
    assert workspace.path.is_dir()
    assert (workspace.path / "src" / "app.py").is_file()


def test_two_tenants_get_separate_paths(repo, tmp_path):
    manager = WorkspaceManager(repo, tmp_path / "ws")
    a = manager.create(spec("ws-1", "tenant-a"))
    b = manager.create(spec("ws-2", "tenant-b"))
    assert a.path != b.path
    assert "tenant-a" in str(a.path) and "tenant-b" in str(b.path)
    assert len(manager.list_paths()) == 2


def test_scope_check_allows_declared_paths(repo, tmp_path):
    manager = WorkspaceManager(repo, tmp_path / "ws")
    workspace = manager.create(spec())
    manager.assert_scope(workspace, ("src/app.py", "tests/test_app.py"))


def test_destroy_removes_the_worktree(repo, tmp_path):
    manager = WorkspaceManager(repo, tmp_path / "ws")
    workspace = manager.create(spec())
    manager.destroy("ws-1")
    assert not workspace.path.exists()
    assert manager.list_paths() == ()


def test_negative_path_traversal_identifiers_are_rejected():
    with pytest.raises(WorkspaceError, match="invalid identifier"):
        WorkspaceSpec(workspace_id="../escape", tenant_id="tenant-a", project_id="p")
    with pytest.raises(WorkspaceError, match="relative"):
        WorkspaceSpec(
            workspace_id="ws",
            tenant_id="tenant-a",
            project_id="p",
            allowed_paths=("/etc",),
        )


def test_negative_cross_tenant_workspace_access_is_denied(repo, tmp_path):
    manager = WorkspaceManager(repo, tmp_path / "ws")
    manager.create(spec("ws-1", "tenant-a"))
    with pytest.raises(WorkspaceError, match="another tenant"):
        manager.get("ws-1", tenant_id="tenant-b")


def test_negative_out_of_scope_and_escaping_changes_are_rejected(repo, tmp_path):
    manager = WorkspaceManager(repo, tmp_path / "ws")
    workspace = manager.create(spec())
    with pytest.raises(WorkspaceError, match="outside allowed scope"):
        manager.assert_scope(workspace, ("docs/secret.md",))
    with pytest.raises(WorkspaceError, match="escapes"):
        manager.assert_scope(workspace, ("../other/file.py",))


def test_negative_duplicate_workspace_is_rejected(repo, tmp_path):
    manager = WorkspaceManager(repo, tmp_path / "ws")
    manager.create(spec())
    with pytest.raises(WorkspaceError, match="exists"):
        manager.create(spec())
