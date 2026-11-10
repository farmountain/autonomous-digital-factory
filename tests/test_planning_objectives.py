import pytest
from pydantic import ValidationError

from adf.planning.objectives import (
    PlanMetrics,
    PlanningConstraints,
    calculate_utility,
    is_feasible,
)


def metrics(**overrides) -> PlanMetrics:
    fields = {
        "quality": 0.8,
        "reliability": 0.9,
        "business_value": 0.7,
        "cost": 1000.0,
        "duration_days": 10.0,
        "security_passed": True,
    }
    fields.update(overrides)
    return PlanMetrics(**fields)


def constraints(**overrides) -> PlanningConstraints:
    fields = {
        "max_cost": 2000.0,
        "max_duration_days": 12.0,
        "minimum_quality": 0.5,
        "minimum_reliability": 0.5,
    }
    fields.update(overrides)
    return PlanningConstraints(**fields)


def test_feasible_when_every_hard_constraint_holds():
    assert is_feasible(metrics(), constraints())


def test_security_failure_makes_a_plan_infeasible():
    assert not is_feasible(metrics(security_passed=False), constraints())


def test_over_budget_is_infeasible():
    assert not is_feasible(metrics(cost=2001.0), constraints())


def test_over_duration_is_infeasible():
    assert not is_feasible(metrics(duration_days=13.0), constraints())


def test_quality_below_minimum_is_infeasible():
    assert not is_feasible(metrics(quality=0.4), constraints())


def test_utility_prefers_the_better_plan():
    cheap_and_good = metrics(cost=500.0, duration_days=5.0, quality=0.9)
    expensive_and_slow = metrics(cost=2000.0, duration_days=20.0, quality=0.9)

    assert calculate_utility(cheap_and_good, 2000.0, 20.0) > calculate_utility(
        expensive_and_slow, 2000.0, 20.0
    )


def test_utility_uses_the_documented_weights():
    plain = metrics(
        quality=1.0,
        reliability=0.0,
        business_value=0.0,
        cost=0.0,
        duration_days=0.5,
    )

    # 0.30*1 + 0.30*0 + 0.20*0 - 0.10*0 - 0.10*(0.5/1.0) = 0.25
    assert calculate_utility(plain, max_cost=1000.0, max_duration=1.0) == pytest.approx(
        0.25
    )


@pytest.mark.parametrize("bad", [0, -1])
def test_utility_rejects_non_positive_normalisation_limits(bad):
    with pytest.raises(ValueError, match="Normalization limits"):
        calculate_utility(metrics(), max_cost=bad, max_duration=1.0)
        calculate_utility(metrics(), max_cost=1.0, max_duration=bad)


def test_metrics_reject_out_of_range_scores():
    with pytest.raises(ValidationError):
        metrics(quality=1.5)

    with pytest.raises(ValidationError):
        metrics(duration_days=0)


def test_constraints_require_positive_limits():
    with pytest.raises(ValidationError):
        constraints(max_cost=0)
