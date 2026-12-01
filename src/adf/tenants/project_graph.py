"""Cross-project asset dependency (W7-G13).

Assets belong to a project and a tenant. Dependencies may cross projects within
one tenant; cross-tenant sharing requires an explicit grant. Impact analysis
returns the projects that must be revalidated when an asset changes.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ProjectAsset:
    asset_key: str
    project_id: str
    tenant_id: str
    version: str


@dataclass
class ProjectDependencyGraph:
    assets: dict[str, ProjectAsset] = field(default_factory=dict)
    _edges: list[tuple[str, str]] = field(
        default_factory=list
    )  # dependent -> dependency
    _grants: set[tuple[str, str]] = field(default_factory=set)

    def add_asset(self, asset: ProjectAsset) -> None:
        if asset.asset_key in self.assets:
            raise ValueError(f"asset {asset.asset_key} already registered")
        self.assets[asset.asset_key] = asset

    def grant_sharing(self, tenant_id: str, other_tenant_id: str) -> None:
        self._grants.add((tenant_id, other_tenant_id))

    def add_dependency(self, dependent_key: str, dependency_key: str) -> None:
        dependent = self.assets.get(dependent_key)
        dependency = self.assets.get(dependency_key)
        if dependent is None or dependency is None:
            raise ValueError("both assets must be registered")
        if (
            dependent.tenant_id != dependency.tenant_id
            and (
                dependent.tenant_id,
                dependency.tenant_id,
            )
            not in self._grants
        ):
            raise PermissionError("cross-tenant dependency requires an explicit grant")
        if dependent_key == dependency_key:
            raise ValueError("asset cannot depend on itself")
        if self._reaches(dependency_key, dependent_key):
            raise ValueError("dependency would create a cycle")
        self._edges.append((dependent_key, dependency_key))

    def _dependencies(self, key: str) -> list[str]:
        return [target for source, target in self._edges if source == key]

    def _reaches(self, start: str, target: str) -> bool:
        seen: set[str] = set()
        frontier = [start]
        while frontier:
            current = frontier.pop()
            if current == target:
                return True
            if current in seen:
                continue
            seen.add(current)
            frontier.extend(self._dependencies(current))
        return False

    def impact_projects(self, changed_key: str) -> tuple[str, ...]:
        if changed_key not in self.assets:
            raise ValueError(f"unknown asset {changed_key}")
        projects: set[str] = set()
        changed = True
        affected = {changed_key}
        while changed:
            changed = False
            for source, target in self._edges:
                if target in affected and source not in affected:
                    affected.add(source)
                    changed = True
        for key in affected:
            if key != changed_key:
                projects.add(self.assets[key].project_id)
        return tuple(sorted(projects))

    def dependencies(self, key: str) -> tuple[ProjectAsset, ...]:
        return tuple(self.assets[target] for target in self._dependencies(key))
