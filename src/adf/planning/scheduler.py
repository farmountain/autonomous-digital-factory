"""Scheduling over a validated task DAG.

`calculate_critical_path` is the Week 2 section 4 deliverable (CPM).
`execution_layers` is an additional wave helper kept from the DAG engine work;
it is not part of the handout's `scheduler.py` listing.
"""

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


def calculate_critical_path(
    graph: nx.DiGraph,
    durations: dict[str, float],
) -> tuple[list[str], float]:
    """Return the longest dependency path and the project's minimum duration.

    Each edge carries the duration of its source node, so
    ``nx.dag_longest_path`` maximises the sum of the intermediate nodes; the
    final node's duration is added when the path is summed.
    """

    if not nx.is_directed_acyclic_graph(graph):
        raise ValueError("Graph must be acyclic.")

    if set(graph.nodes) != set(durations):
        raise ValueError("Every graph node must have exactly one duration.")

    for task, duration in durations.items():
        if duration <= 0:
            raise ValueError(f"Invalid duration for {task}")

    weighted_graph = graph.copy()
    for task, duration in durations.items():
        weighted_graph.nodes[task]["duration"] = duration

    for source, target in weighted_graph.edges:
        weighted_graph[source][target]["weight"] = durations[source]

    path = nx.dag_longest_path(weighted_graph, weight="weight")
    total_duration = sum(durations[task] for task in path)

    return path, total_duration
