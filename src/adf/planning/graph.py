"""Dependency graph primitives for ADF planning."""

from __future__ import annotations

import networkx as nx


class DependencyCycleError(Exception):
    pass


class UnknownDependencyError(ValueError):
    """A dependency names a task that is not part of the plan.

    Subclasses ValueError so callers following the handout's snippet
    (`raise ValueError(...)`) catch it with `except ValueError`, while callers
    that care about the specific failure can catch this type.
    """


def validate_dag(tasks: dict[str, list[str]]) -> nx.DiGraph:
    """Build and validate a task dependency graph.

    Every dependency must name a task that exists in ``tasks`` — an unknown id
    is an error, not an implicitly created node, because a task can never be
    "already completed" if it was never defined.
    """

    task_ids = set(tasks)

    unknown = {
        task_id: sorted(set(dependencies) - task_ids)
        for task_id, dependencies in tasks.items()
    }
    unknown = {task_id: missing for task_id, missing in unknown.items() if missing}

    if unknown:
        detail = "; ".join(
            f"{task_id} has unknown dependencies: {missing}"
            for task_id, missing in sorted(unknown.items())
        )
        raise UnknownDependencyError(detail)

    graph = nx.DiGraph()

    for task_id, dependencies in tasks.items():
        graph.add_node(task_id)

        for dependency in dependencies:
            graph.add_edge(dependency, task_id)

    if not nx.is_directed_acyclic_graph(graph):
        raise DependencyCycleError("Task dependency graph contains a cycle.")

    return graph


def topological_sort(graph: nx.DiGraph) -> list[str]:
    if not nx.is_directed_acyclic_graph(graph):
        raise DependencyCycleError("Cannot sort a cyclic graph.")

    return list(nx.topological_sort(graph))


def get_ready_tasks(graph: nx.DiGraph, completed: set[str]) -> list[str]:
    ready = []

    for task in graph.nodes:
        if task in completed:
            continue

        dependencies = set(graph.predecessors(task))

        if dependencies.issubset(completed):
            ready.append(task)

    return sorted(ready)
