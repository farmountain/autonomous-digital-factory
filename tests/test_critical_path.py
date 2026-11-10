import pytest

from adf.planning.graph import validate_dag
from adf.planning.scheduler import calculate_critical_path


def test_critical_path():

    graph = validate_dag(
        {
            "A": [],
            "B": ["A"],
            "C": ["A"],
            "D": ["B"],
            "E": ["C"],
            "F": ["D", "E"],
        }
    )

    durations = {
        "A": 2,
        "B": 3,
        "C": 4,
        "D": 2,
        "E": 3,
        "F": 1,
    }

    path, duration = calculate_critical_path(
        graph,
        durations,
    )

    assert path == ["A", "C", "E", "F"]
    assert duration == 10


@pytest.mark.parametrize("bad", [0, -1, -0.5])
def test_critical_path_rejects_invalid_duration(bad):

    graph = validate_dag({"A": []})

    with pytest.raises(ValueError, match="Invalid duration"):
        calculate_critical_path(graph, {"A": bad})


def test_critical_path_requires_a_duration_for_every_task():

    graph = validate_dag({"A": [], "B": ["A"]})

    with pytest.raises(ValueError, match="exactly one duration"):
        calculate_critical_path(graph, {"A": 1})
