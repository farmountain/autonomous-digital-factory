"""W12-D7 — 12-week capstone strategy comparison with faults."""

from __future__ import annotations

from adf.optimization.capstone import Strategy, compare, run_strategy
from adf.optimization.matching import BuyerRequest
from adf.optimization.state import ProviderState


def providers():
    return [
        ProviderState("cheap", 90.0, 20, 48.0, 0.85, 0),
        ProviderState("reliable", 120.0, 20, 24.0, 0.98, 0),
        ProviderState("fast", 150.0, 10, 12.0, 0.95, 0),
    ]


def requests():
    return [
        BuyerRequest("b1", 5, 130.0, 36.0),
        BuyerRequest("b2", 5, 130.0, 36.0),
    ]


def test_three_strategies_respect_hard_constraints_and_capacity():
    reports = compare(requests(), providers())
    assert set(reports) == {"LOWEST_PRICE", "RULE_BASED", "OPTIMIZER"}
    for report in reports.values():
        assert report.assigned + report.unassigned == 2
        assert report.total_cost > 0


def test_optimizer_prefers_reliability_over_cheapest_price():
    low = run_strategy(Strategy.LOWEST_PRICE, requests(), providers())
    opt = run_strategy(Strategy.OPTIMIZER, requests(), providers())
    assert low.assigned == opt.assigned
    assert opt.verified_rate >= low.verified_rate


def test_fault_evidence_from_one_provider_reduces_verified_rate():
    report = run_strategy(
        Strategy.LOWEST_PRICE,
        requests(),
        providers(),
        fraud_providers=frozenset({"reliable"}),
    )
    assert report.verified_rate < 1.0
    assert report.cost_per_verified is None or report.cost_per_verified > 0


def test_demand_spike_leaves_requests_unassigned_not_over_allocated():
    report = run_strategy(
        Strategy.OPTIMIZER,
        [BuyerRequest(f"b{i}", 20, 200.0, 36.0) for i in range(10)],
        providers(),
    )
    assert report.unassigned > 0
    assert report.assigned * 20 <= 50


def test_negative_price_spike_exceeds_budget_and_yields_no_assignment():
    spiked = [ProviderState("cheap", 900.0, 20, 48.0, 0.85, 0)]
    report = run_strategy(Strategy.LOWEST_PRICE, requests(), spiked)
    assert report.assigned == 0
    assert report.unassigned == 2
    assert report.verified_rate == 0.0
