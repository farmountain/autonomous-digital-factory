"""W12-D1 — network state provenance, capacity and concentration."""

from __future__ import annotations

import pytest

from adf.optimization.state import NetworkState, ProviderState


def provider(
    provider_id: str,
    capacity: int,
    *,
    observed_at: float = 1000.0,
    confidence: float = 1.0,
) -> ProviderState:
    return ProviderState(
        provider_id, 100.0, capacity, 24.0, 0.95, observed_at, confidence
    )


def test_state_reports_capacity_and_concentration():
    state = NetworkState(
        1000.0, demand=20, providers=[provider("a", 60), provider("b", 40)]
    )
    assert state.available_capacity() == 100
    assert state.concentration() == pytest.approx(0.36 + 0.16)
    assert state.usable() is True


def test_negative_stale_low_confidence_and_demand_overflow_are_flagged():
    state = NetworkState(
        1000.0,
        demand=200,
        providers=[provider("a", 10, observed_at=-3000.0, confidence=0.2)],
    )
    issues = state.quality()
    assert any("stale" in issue for issue in issues)
    assert any("low confidence" in issue for issue in issues)
    assert any("demand exceeds" in issue for issue in issues)
    assert state.usable() is False


def test_negative_no_observations_is_flagged():
    state = NetworkState(1000.0, demand=1, providers=[])
    assert "no provider observations" in state.quality()


def test_negative_invalid_provider_values_are_rejected():
    with pytest.raises(ValueError, match="invalid"):
        ProviderState("a", -1, 1, 1, 1, 0)
    with pytest.raises(ValueError, match="within 0..1"):
        ProviderState("a", 1, 1, 1, 1.5, 0)
