"""W8-D5 — versioned asset graph, resolution and impact analysis."""

from __future__ import annotations

import pytest

from adf.assets.graph import AssetGraph, Dependency, satisfies
from adf.assets.models import AssetIdentity, AssetRecord, AssetType


def record(asset_id: str, version: str = "1.0.0") -> AssetRecord:
    return AssetRecord(
        AssetIdentity("tenant-a", asset_id, AssetType.API, asset_id, version)
    )


def graph() -> AssetGraph:
    result = AssetGraph()
    for name in ("a", "b", "c"):
        result.add_asset(record(name))
    result.add_dependency(Dependency("tenant-a/a@1.0.0", "tenant-a/b@1.0.0", ">=1.0.0"))
    result.add_dependency(Dependency("tenant-a/b@1.0.0", "tenant-a/c@1.0.0", "^1.0.0"))
    return result


def test_resolution_returns_dependencies_first():
    assert graph().resolve("tenant-a/a@1.0.0") == (
        "tenant-a/c@1.0.0",
        "tenant-a/b@1.0.0",
        "tenant-a/a@1.0.0",
    )


def test_impact_lists_every_dependent():
    assert graph().impact("tenant-a/c@1.0.0") == (
        "tenant-a/a@1.0.0",
        "tenant-a/b@1.0.0",
    )


def test_version_requirements_are_checked():
    assert satisfies("1.4.2", ">=1.0.0") is True
    assert satisfies("1.4.2", "^1.0.0") is True
    assert satisfies("2.0.0", "^1.0.0") is False
    assert satisfies("1.0.0", "1.0.0") is True


def test_negative_cycle_self_edge_and_missing_target_are_rejected():
    g = graph()
    with pytest.raises(ValueError, match="cycle"):
        g.add_dependency(Dependency("tenant-a/c@1.0.0", "tenant-a/a@1.0.0", ">=1.0.0"))
    with pytest.raises(ValueError, match="itself"):
        g.add_dependency(Dependency("tenant-a/a@1.0.0", "tenant-a/a@1.0.0", ">=1.0.0"))
    with pytest.raises(ValueError, match="unknown target"):
        g.add_dependency(Dependency("tenant-a/a@1.0.0", "tenant-a/z@1.0.0", ">=1.0.0"))


def test_negative_unsatisfied_requirement_and_unknown_asset_are_rejected():
    g = graph()
    with pytest.raises(ValueError, match="does not satisfy"):
        g.add_dependency(Dependency("tenant-a/c@1.0.0", "tenant-a/a@1.0.0", ">=9.0.0"))
    with pytest.raises(ValueError, match="unknown asset"):
        g.resolve("tenant-a/z@1.0.0")
    with pytest.raises(ValueError, match="unknown asset"):
        g.impact("tenant-a/z@1.0.0")
