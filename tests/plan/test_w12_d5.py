"""W12-D5 — Monte Carlo digital twin and reality-gap gate."""

from __future__ import annotations

import pytest

from adf.optimization.state import ProviderState
from adf.optimization.twin import compare_to_reality, simulate


def providers():
    return [
        ProviderState("a", 100.0, 10, 24.0, 0.95, 0),
        ProviderState("b", 90.0, 20, 48.0, 0.90, 0),
    ]


def test_simulation_is_deterministic_and_reports_tails():
    first = simulate(providers(), 30, runs=200, seed=11)
    second = simulate(providers(), 30, runs=200, seed=11)
    assert first == second
    assert first.p95_cost >= first.mean_cost
    assert 0.0 <= first.late_rate <= 1.0
    assert 0.0 < first.utilization <= 1.0


def test_negative_simulation_reality_gap_blocks_release():
    simulated = simulate(providers(), 30, runs=200)
    far = compare_to_reality(simulated, observed_p95_cost=simulated.p95_cost * 3)
    assert far.release_allowed is False
    assert any("gap" in reason for reason in far.reasons)
    close = compare_to_reality(simulated, observed_p95_cost=simulated.p95_cost)
    assert close.release_allowed is True


def test_negative_missing_observation_or_bad_runs_are_rejected():
    simulated = simulate(providers(), 10, runs=10)
    missing = compare_to_reality(simulated, observed_p95_cost=0.0)
    assert missing.release_allowed is False
    with pytest.raises(ValueError, match="positive"):
        simulate(providers(), 10, runs=0)
    with pytest.raises(ValueError, match="no providers"):
        simulate([], 10)
