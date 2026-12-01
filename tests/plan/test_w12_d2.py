"""W12-D2 — constrained greedy assignment and concentration."""

from __future__ import annotations

from adf.optimization.matching import BuyerRequest, assign
from adf.optimization.state import ProviderState


def providers():
    return [
        ProviderState("a", 100.0, 10, 24.0, 0.95, 0),
        ProviderState("b", 90.0, 10, 48.0, 0.90, 0),
    ]


def test_assignment_respects_capacity_and_never_over_allocates():
    requests = [BuyerRequest("x", 5, 130, 36), BuyerRequest("y", 5, 130, 36)]
    result = assign(requests, providers())
    assert sum(item.quantity for item in result.assignments) <= 20
    assert len(result.assignments) == 2
    assert {item.provider_id for item in result.assignments} == {"a"}


def test_negative_infeasible_buyer_is_left_unassigned():
    result = assign([BuyerRequest("x", 1, 10.0, 1.0)], providers())
    assert "x" in result.unassigned
    assert result.assignments == []


def test_concentration_reflects_single_provider_dependence():
    result = assign([BuyerRequest("x", 1, 130, 36)], providers())
    assert result.concentration() == 1.0


def test_negative_deadline_and_budget_are_hard_constraints():
    result = assign([BuyerRequest("x", 1, 50.0, 36)], providers())
    assert result.assignments == []
    assert "no feasible" in result.unassigned["x"]
