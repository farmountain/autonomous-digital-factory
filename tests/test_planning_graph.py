import networkx as nx
import pytest

from adf.planning.graph import (
    DependencyCycleError,
    UnknownDependencyError,
    get_ready_tasks,
    topological_sort,
    validate_dag,
)
from adf.planning.scheduler import execution_layers


def test_valid_dag():

    tasks = {
        "T1": [],
        "T2": ["T1"],
        "T3": ["T1"],
        "T4": ["T2", "T3"],
    }

    graph = validate_dag(tasks)

    order = topological_sort(graph)

    assert order.index("T1") < order.index("T2")
    assert order.index("T1") < order.index("T3")
    assert order.index("T2") < order.index("T4")
    assert order.index("T3") < order.index("T4")


def test_cycle_is_rejected():

    tasks = {
        "T1": ["T3"],
        "T2": ["T1"],
        "T3": ["T2"],
    }

    with pytest.raises(DependencyCycleError):
        validate_dag(tasks)


def test_ready_tasks():

    graph = validate_dag(
        {
            "T1": [],
            "T2": ["T1"],
            "T3": ["T1"],
            "T4": ["T2", "T3"],
        }
    )

    ready = get_ready_tasks(
        graph,
        completed={"T1"},
    )

    assert ready == ["T2", "T3"]


def test_unknown_dependency_is_rejected():
    """A dependency id that is not a task in the plan must not be invented.

    The handout's snippet raises ValueError; the dedicated error is a ValueError
    subclass so both `except ValueError` and `except UnknownDependencyError` work.
    """

    tasks = {"T1": ["GHOST"]}

    with pytest.raises(UnknownDependencyError) as excinfo:
        validate_dag(tasks)

    assert isinstance(excinfo.value, ValueError)
    assert "T1 has unknown dependencies" in str(excinfo.value)
    assert "GHOST" in str(excinfo.value)


def test_unknown_dependencies_are_listed_per_task():

    tasks = {"T1": ["GHOST"], "T2": ["PHANTOM", "T1"]}

    with pytest.raises(ValueError, match="T2 has unknown dependencies"):
        validate_dag(tasks)


def test_self_dependency_is_a_cycle():

    with pytest.raises(DependencyCycleError):
        validate_dag({"T1": ["T1"]})


def test_empty_plan_is_valid():

    graph = validate_dag({})

    assert graph.number_of_nodes() == 0
    assert topological_sort(graph) == []
    assert get_ready_tasks(graph, completed=set()) == []


def test_completed_ids_outside_the_graph_do_not_unlock_anything():

    graph = validate_dag({"T1": [], "T2": ["T1"]})

    ready = get_ready_tasks(graph, completed={"GHOST"})

    assert ready == ["T1"]


def test_nothing_is_ready_when_all_tasks_are_completed():

    graph = validate_dag({"T1": [], "T2": ["T1"]})

    assert get_ready_tasks(graph, completed={"T1", "T2"}) == []


def test_topological_sort_rejects_a_cyclic_graph_built_by_hand():

    graph = nx.DiGraph([("A", "B"), ("B", "A")])

    with pytest.raises(DependencyCycleError):
        topological_sort(graph)


def test_scheduler_layers_respect_dependencies():

    graph = validate_dag(
        {
            "T1": [],
            "T2": ["T1"],
            "T3": ["T1"],
            "T4": ["T2", "T3"],
        }
    )

    assert execution_layers(graph) == [["T1"], ["T2", "T3"], ["T4"]]


def test_scheduler_rejects_a_cyclic_graph():

    graph = nx.DiGraph([("A", "B"), ("B", "A")])

    with pytest.raises(DependencyCycleError):
        execution_layers(graph)
