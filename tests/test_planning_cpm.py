import networkx as nx
import pytest

from adf.planning.graph import validate_dag
from adf.planning.scheduler import (
    analyze_schedule,
    calculate_critical_path,
    execution_layers,
)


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


def test_analysis_identifies_every_critical_task():
    """Zero-slack tasks, not just the nodes on one longest path."""

    graph = build_expense_graph()
    durations = {"A": 2, "B": 3, "C": 4, "D": 2, "E": 3, "F": 1}

    analysis = analyze_schedule(graph, durations)

    assert analysis.project_duration == 10
    assert set(analysis.critical_tasks) == {"A", "C", "E", "F"}
    assert analysis.slack["A"] == 0
    assert analysis.slack["C"] == 0
    assert analysis.slack["B"] == 2
    assert analysis.slack["D"] == 2
    assert analysis.earliest_start["F"] == 9
    assert analysis.latest_finish["A"] == 2


def test_analysis_marks_both_arms_of_a_tie_critical():
    graph = validate_dag({"A": [], "B": ["A"], "C": ["A"], "D": ["B"], "E": ["C"]})
    durations = {"A": 1, "B": 2, "C": 2, "D": 1, "E": 1}

    analysis = analyze_schedule(graph, durations)

    assert analysis.project_duration == 4
    assert set(analysis.critical_tasks) == {"A", "B", "C", "D", "E"}


def test_analysis_handles_fractional_durations():
    graph = validate_dag({"A": [], "B": ["A"]})

    analysis = analyze_schedule(graph, {"A": 1.5, "B": 2.25})

    assert analysis.project_duration == pytest.approx(3.75)
    assert analysis.critical_tasks == ("A", "B")


def test_analysis_rejects_incomplete_durations():
    graph = build_expense_graph()

    with pytest.raises(ValueError, match="exactly one duration"):
        analyze_schedule(graph, {"A": 1, "B": 1})


def test_analysis_rejects_non_positive_durations():
    graph = validate_dag({"A": []})

    with pytest.raises(ValueError, match="Invalid duration"):
        analyze_schedule(graph, {"A": 0})


def test_analysis_rejects_cyclic_graph():
    cyclic = nx.DiGraph([("A", "B"), ("B", "A")])

    with pytest.raises(ValueError, match="acyclic"):
        analyze_schedule(cyclic, {"A": 1, "B": 1})
