"""Gap closure — W7-G13 cross-project dependency and impact."""

from __future__ import annotations

import pytest

from adf.tenants.project_graph import ProjectAsset, ProjectDependencyGraph


def graph() -> ProjectDependencyGraph:
    item = ProjectDependencyGraph()
    item.add_asset(ProjectAsset("a/1@1.0.0", "p1", "tenant-a", "1.0.0"))
    item.add_asset(ProjectAsset("b/1@1.0.0", "p2", "tenant-a", "1.0.0"))
    item.add_asset(ProjectAsset("c/1@1.0.0", "p3", "tenant-a", "1.0.0"))
    item.add_dependency("b/1@1.0.0", "a/1@1.0.0")
    item.add_dependency("c/1@1.0.0", "b/1@1.0.0")
    return item


def test_impact_crosses_projects_transitively():
    assert graph().impact_projects("a/1@1.0.0") == ("p2", "p3")
    assert graph().dependencies("b/1@1.0.0")[0].project_id == "p1"


def test_negative_cycle_and_self_dependency_are_rejected():
    item = graph()
    with pytest.raises(ValueError, match="cycle"):
        item.add_dependency("a/1@1.0.0", "c/1@1.0.0")
    with pytest.raises(ValueError, match="itself"):
        item.add_dependency("a/1@1.0.0", "a/1@1.0.0")


def test_negative_cross_tenant_dependency_needs_a_grant():
    item = graph()
    item.add_asset(ProjectAsset("x/1@1.0.0", "px", "tenant-b", "1.0.0"))
    with pytest.raises(PermissionError, match="grant"):
        item.add_dependency("x/1@1.0.0", "a/1@1.0.0")
    item.grant_sharing("tenant-b", "tenant-a")
    item.add_dependency("x/1@1.0.0", "a/1@1.0.0")
    assert "p3" in item.impact_projects("a/1@1.0.0")
