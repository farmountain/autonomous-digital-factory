from collections import deque

import networkx as nx

class DependencyCycleError(Exception):
    pass

def validate_dag(
    tasks: dict[str, list[str]],
) -> nx.DiGraph:

    graph = nx.DiGraph()

    for task_id, dependencies in tasks.items():

        graph.add_node(task_id)

        for dependency in dependencies:

            graph.add_edge(dependency, task_id)

    if not nx.is_directed_acyclic_graph(graph):

        raise DependencyCycleError(
            "Task dependency graph contains a cycle."
        )

    return graph

def topological_sort(
    graph: nx.DiGraph,
) -> list[str]:

    if not nx.is_directed_acyclic_graph(graph):

        raise DependencyCycleError(
            "Cannot sort a cyclic graph."
        )

    return list(nx.topological_sort(graph))

def get_ready_tasks(
    graph: nx.DiGraph,
    completed: set[str],
) -> list[str]:

    ready = []

    for task in graph.nodes:

        if task in completed:
            continue

        dependencies = set(graph.predecessors(task))

        if dependencies.issubset(completed):
            ready.append(task)

    return sorted(ready)
