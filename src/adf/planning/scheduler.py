"""Wave scheduler over a validated task DAG."""

from __future__ import annotations

import networkx as nx

from adf.planning.graph import DependencyCycleError


def execution_layers(graph: nx.DiGraph) -> list[list[str]]:
    """Group tasks into waves whose dependencies all sit in earlier waves."""

    remaining = graph.copy()
    layers: list[list[str]] = []

    while remaining.number_of_nodes():
        ready = sorted(
            node for node in remaining.nodes if remaining.in_degree(node) == 0
        )

        if not ready:
            raise DependencyCycleError("Cannot schedule a cyclic graph.")

        layers.append(ready)
        remaining.remove_nodes_from(ready)

    return layers
