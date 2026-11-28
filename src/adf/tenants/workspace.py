"""Isolated git-worktree workspaces per tenant/project (W7-D3).

A workspace is a real `git worktree` at a path derived from tenant, project and
workspace id. Paths are validated so a workspace can never escape the workspace
root, and changed files are checked against the workspace's allowed paths.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")


class WorkspaceError(ValueError):
    pass


@dataclass(frozen=True)
class WorkspaceSpec:
    workspace_id: str
    tenant_id: str
    project_id: str
    base_ref: str = "HEAD"
    allowed_paths: tuple[str, ...] = ("src/", "tests/")

    def __post_init__(self) -> None:
        for name in (self.workspace_id, self.tenant_id, self.project_id):
            if not _ID.match(name):
                raise WorkspaceError(f"invalid identifier: {name!r}")
        if not self.allowed_paths:
            raise WorkspaceError("workspace must declare allowed paths")
        for path in self.allowed_paths:
            if path.startswith("/") or ".." in Path(path).parts:
                raise WorkspaceError(f"allowed path must be relative: {path}")


@dataclass(frozen=True)
class Workspace:
    spec: WorkspaceSpec
    path: Path


class WorkspaceManager:
    def __init__(self, repo_root: Path, workspace_root: Path) -> None:
        self.repo_root = Path(repo_root).resolve()
        self.workspace_root = Path(workspace_root).resolve()
        self._workspaces: dict[str, Workspace] = {}

    def _path_for(self, spec: WorkspaceSpec) -> Path:
        path = (
            self.workspace_root / spec.tenant_id / spec.project_id / spec.workspace_id
        )
        resolved = path.resolve()
        if self.workspace_root not in resolved.parents:
            raise WorkspaceError("workspace path escapes the workspace root")
        return resolved

    def create(self, spec: WorkspaceSpec) -> Workspace:
        if spec.workspace_id in self._workspaces:
            raise WorkspaceError(f"workspace {spec.workspace_id} exists")
        path = self._path_for(spec)
        path.parent.mkdir(parents=True, exist_ok=True)
        completed = subprocess.run(
            [
                "git",
                "-C",
                str(self.repo_root),
                "worktree",
                "add",
                "--detach",
                str(path),
                spec.base_ref,
            ],
            capture_output=True,
            text=True,
        )
        if completed.returncode != 0:
            raise WorkspaceError(completed.stderr.strip() or "worktree add failed")
        workspace = Workspace(spec=spec, path=path)
        self._workspaces[spec.workspace_id] = workspace
        return workspace

    def get(self, workspace_id: str, *, tenant_id: str) -> Workspace:
        workspace = self._workspaces.get(workspace_id)
        if workspace is None:
            raise KeyError(workspace_id)
        if workspace.spec.tenant_id != tenant_id:
            raise WorkspaceError("workspace belongs to another tenant")
        return workspace

    def assert_scope(
        self, workspace: Workspace, changed_paths: tuple[str, ...]
    ) -> None:
        for changed in changed_paths:
            candidate = Path(changed)
            if candidate.is_absolute() or ".." in candidate.parts:
                raise WorkspaceError(f"changed path escapes the workspace: {changed}")
            if not any(
                changed == allowed.rstrip("/") or changed.startswith(allowed)
                for allowed in workspace.spec.allowed_paths
            ):
                raise WorkspaceError(f"changed path outside allowed scope: {changed}")

    def destroy(self, workspace_id: str) -> None:
        workspace = self._workspaces.pop(workspace_id)
        completed = subprocess.run(
            [
                "git",
                "-C",
                str(self.repo_root),
                "worktree",
                "remove",
                "--force",
                str(workspace.path),
            ],
            capture_output=True,
            text=True,
        )
        if completed.returncode != 0:
            raise WorkspaceError(completed.stderr.strip() or "worktree remove failed")

    def list_paths(self) -> tuple[str, ...]:
        return tuple(
            sorted(str(workspace.path) for workspace in self._workspaces.values())
        )
