import networkx as nx
import pytest

from adf.planning.graph import validate_dag
from adf.planning.scheduler import calculate_critical_path, execution_layers


def build_expense_graph() -> nx.DiGraph:
    return validate_dag(
        {
            "A": [],
            "B": ["A"],
            "C": ["A"],
            "D": ["B"],
            "E": ["C"],
            "F": ["D", "E"],
        }
    )


def test_critical_path():
    graph = build_expense_graph()

    durations = {"A": 2, "B": 3, "C": 4, "D": 2, "E": 3, "F": 1}

    path, duration = calculate_critical_path(graph, durations)

    assert path == ["A", "C", "E", "F"]
    assert duration == 10


def test_single_node_project():
    graph = validate_dag({"A": []})

    path, duration = calculate_critical_path(graph, {"A": 3})

    assert path == ["A"]
    assert duration == 3


def test_critical_path_rejects_cyclic_graph():
    cyclic = nx.DiGraph([("A", "B"), ("B", "A")])

    with pytest.raises(ValueError, match="acyclic"):
        calculate_critical_path(cyclic, {"A": 1, "B": 1})


def test_critical_path_requires_a_duration_for_every_node():
    graph = build_expense_graph()

    with pytest.raises(ValueError, match="exactly one duration"):
        calculate_critical_path(graph, {"A": 2, "B": 3})


def test_critical_path_rejects_extra_durations():
    graph = validate_dag({"A": []})

    with pytest.raises(ValueError, match="exactly one duration"):
        calculate_critical_path(graph, {"A": 1, "GHOST": 2})


@pytest.mark.parametrize("bad", [0, -1, -0.5])
def test_critical_path_rejects_non_positive_duration(bad):
    graph = validate_dag({"A": []})

    with pytest.raises(ValueError, match="Invalid duration"):
        calculate_critical_path(graph, {"A": bad})


def test_wave_scheduler_still_works_beside_cpm():
    graph = build_expense_graph()

    assert execution_layers(graph) == [["A"], ["B", "C"], ["D", "E"], ["F"]]
