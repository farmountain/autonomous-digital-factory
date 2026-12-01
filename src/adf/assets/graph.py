"""Versioned asset dependency graph (W8-D5).

Edges carry a version requirement. Adding an edge that would create a cycle, or
whose requirement the target does not satisfy, is rejected. Resolution is
topological with dependencies first; impact analysis returns every dependent.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import networkx as nx

from adf.assets.models import AssetRecord

_SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def _parse(version: str) -> tuple[int, int, int]:
    match = _SEMVER.match(version)
    if not match:
        raise ValueError(f"invalid version {version}")
    return tuple(int(part) for part in match.groups())  # type: ignore[return-value]


def satisfies(version: str, requirement: str) -> bool:
    requirement = requirement.strip()
    if requirement.startswith(">="):
        return _parse(version) >= _parse(requirement[2:].strip())
    if requirement.startswith("^"):
        wanted = _parse(requirement[1:].strip())
        current = _parse(version)
        if wanted[0] > 0:
            return current >= wanted and current[0] == wanted[0]
        if wanted[1] > 0:
            return current >= wanted and current[:2] == wanted[:2]
        return current == wanted
    return _parse(version) == _parse(requirement)


@dataclass(frozen=True)
class Dependency:
    source_key: str
    target_key: str
    requirement: str


class AssetGraph:
    def __init__(self) -> None:
        self._graph = nx.DiGraph()
        self._versions: dict[str, str] = {}

    def add_asset(self, record: AssetRecord) -> None:
        key = record.identity.key
        self._graph.add_node(
            key,
            asset_type=record.identity.asset_type.value,
            version=record.identity.version,
            tenant=record.identity.tenant_id,
        )
        self._versions[key] = record.identity.version

    def add_dependency(self, dependency: Dependency) -> None:
        if dependency.source_key not in self._graph:
            raise ValueError(f"unknown source {dependency.source_key}")
        if dependency.target_key not in self._graph:
            raise ValueError(f"unknown target {dependency.target_key}")
        if not satisfies(self._versions[dependency.target_key], dependency.requirement):
            raise ValueError(
                f"{dependency.target_key} does not satisfy {dependency.requirement}"
            )
        if dependency.source_key == dependency.target_key:
            raise ValueError("asset cannot depend on itself")
        if nx.has_path(self._graph, dependency.target_key, dependency.source_key):
            raise ValueError("dependency would create a cycle")
        self._graph.add_edge(
            dependency.source_key,
            dependency.target_key,
            requirement=dependency.requirement,
        )

    def resolve(self, asset_key: str) -> tuple[str, ...]:
        if asset_key not in self._graph:
            raise ValueError(f"unknown asset {asset_key}")
        order = list(
            nx.topological_sort(
                self._graph.subgraph(
                    nx.descendants(self._graph, asset_key) | {asset_key}
                )
            )
        )
        order.reverse()
        return tuple(order)

    def impact(self, asset_key: str) -> tuple[str, ...]:
        if asset_key not in self._graph:
            raise ValueError(f"unknown asset {asset_key}")
        return tuple(sorted(nx.ancestors(self._graph, asset_key)))

    def missing_dependencies(self) -> tuple[str, ...]:
        return tuple(
            sorted(
                target
                for target in self._graph.nodes
                if self._graph.in_degree(target) == 0
                and self._graph.out_degree(target) == 0
            )
        )
