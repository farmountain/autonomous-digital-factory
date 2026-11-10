"""Scheduling over a validated task DAG.

`calculate_critical_path` is the Week 2 section 4 deliverable (CPM).
`execution_layers` is an additional wave helper kept from the DAG engine work;
it is not part of the handout's `scheduler.py` listing.
"""

from __future__ import annotations

from dataclasses import dataclass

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


@dataclass(frozen=True)
class ScheduleAnalysis:
    """Per-task CPM figures. Critical tasks are those with zero slack."""

    project_duration: float
    critical_tasks: tuple[str, ...]
    earliest_start: dict[str, float]
    earliest_finish: dict[str, float]
    latest_start: dict[str, float]
    latest_finish: dict[str, float]
    slack: dict[str, float]


def _validated_durations(
    graph: nx.DiGraph,
    durations: dict[str, float],
) -> None:
    if not nx.is_directed_acyclic_graph(graph):
        raise ValueError("Graph must be acyclic.")

    if set(graph.nodes) != set(durations):
        raise ValueError("Every graph node must have exactly one duration.")

    for task, duration in durations.items():
        if duration <= 0:
            raise ValueError(f"Invalid duration for {task}")


def analyze_schedule(
    graph: nx.DiGraph,
    durations: dict[str, float],
) -> ScheduleAnalysis:
    """Forward/backward pass over the DAG: ES, EF, LS, LF and slack per task."""

    _validated_durations(graph, durations)
    order = list(nx.topological_sort(graph))

    earliest_start: dict[str, float] = {}
    earliest_finish: dict[str, float] = {}
    for task in order:
        predecessors = list(graph.predecessors(task))
        earliest_start[task] = max(
            (earliest_finish[item] for item in predecessors), default=0.0
        )
        earliest_finish[task] = earliest_start[task] + durations[task]

    project_duration = max(earliest_finish.values(), default=0.0)

    latest_start: dict[str, float] = {}
    latest_finish: dict[str, float] = {}
    for task in reversed(order):
        successors = list(graph.successors(task))
        latest_finish[task] = min(
            (latest_start[item] for item in successors), default=project_duration
        )
        latest_start[task] = latest_finish[task] - durations[task]

    slack = {task: latest_start[task] - earliest_start[task] for task in order}
    critical = tuple(sorted(task for task in order if abs(slack[task]) < 1e-9))

    return ScheduleAnalysis(
        project_duration=project_duration,
        critical_tasks=critical,
        earliest_start=earliest_start,
        earliest_finish=earliest_finish,
        latest_start=latest_start,
        latest_finish=latest_finish,
        slack=slack,
    )


def calculate_critical_path(
    graph: nx.DiGraph,
    durations: dict[str, float],
) -> tuple[list[str], float]:
    """Return the longest dependency path and the project's minimum duration.

    Each edge carries the duration of its source node, so
    ``nx.dag_longest_path`` maximises the sum of the intermediate nodes; the
    final node's duration is added when the path is summed.
    """

    _validated_durations(graph, durations)

    weighted_graph = graph.copy()
    for task, duration in durations.items():
        weighted_graph.nodes[task]["duration"] = duration

    for source, target in weighted_graph.edges:
        weighted_graph[source][target]["weight"] = durations[source]

    path = nx.dag_longest_path(weighted_graph, weight="weight")
    total_duration = sum(durations[task] for task in path)

    return path, total_duration
