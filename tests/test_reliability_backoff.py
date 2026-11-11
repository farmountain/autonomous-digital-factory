"""Bounded backoff and circuit breaking (Week 5)."""

import random

import pytest

from adf.reliability.backoff import CircuitBreaker, CircuitState, RetryBudget


def test_delay_grows_and_is_capped():
    budget = RetryBudget(base_delay_s=1.0, multiplier=2.0, max_delay_s=3.0)

    assert budget.nominal_delay(1) == 1.0
    assert budget.nominal_delay(2) == 2.0
    assert budget.nominal_delay(3) == 3.0
    assert budget.nominal_delay(10) == 3.0


def test_jitter_stays_within_bounds_and_never_exceeds_the_cap():
    budget = RetryBudget(base_delay_s=1.0, max_delay_s=2.0, jitter_fraction=0.5)

    for seed in range(50):
        value = budget.delay(2, random.Random(seed))
        assert 0.0 <= value <= 2.0


def test_delay_is_deterministic_for_a_seed():
    budget = RetryBudget(base_delay_s=1.0)

    assert budget.delay(3, random.Random(7)) == budget.delay(3, random.Random(7))


def test_zero_jitter_is_exact():
    budget = RetryBudget(base_delay_s=2.0, jitter_fraction=0.0)

    assert budget.delay(1) == 2.0


def test_allows_respects_attempts_and_deadline():
    budget = RetryBudget(max_attempts=2, deadline_s=10.0)

    assert budget.allows(0, 0.0)
    assert budget.allows(1, 9.9)
    assert not budget.allows(2, 0.0)
    assert not budget.allows(1, 10.0)


def test_attempt_must_be_positive():
    with pytest.raises(ValueError):
        RetryBudget().nominal_delay(0)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_attempts": 0},
        {"base_delay_s": -1.0},
        {"multiplier": 0.5},
        {"jitter_fraction": 1.5},
        {"deadline_s": 0},
    ],
)
def test_invalid_budgets_are_rejected(kwargs):
    with pytest.raises(ValueError):
        RetryBudget(**kwargs)


def test_breaker_opens_after_threshold_and_blocks_until_cooldown():
    breaker = CircuitBreaker(failure_threshold=2, cooldown_s=10.0)

    assert breaker.allow(now=0.0)
    breaker.record_failure(now=1.0)
    assert breaker.state is CircuitState.CLOSED
    breaker.record_failure(now=2.0)

    assert breaker.state is CircuitState.OPEN
    assert not breaker.allow(now=5.0)
    assert breaker.allow(now=12.0)  # cooldown elapsed -> half open
    assert breaker.state is CircuitState.HALF_OPEN


def test_half_open_allows_exactly_one_trial():
    breaker = CircuitBreaker(failure_threshold=1, cooldown_s=1.0)
    breaker.record_failure(now=0.0)

    assert breaker.allow(now=2.0) is True
    assert breaker.allow(now=2.0) is False


def test_half_open_success_closes_the_breaker():
    breaker = CircuitBreaker(failure_threshold=1, cooldown_s=1.0)
    breaker.record_failure(now=0.0)
    breaker.allow(now=2.0)
    breaker.record_success()

    assert breaker.state is CircuitState.CLOSED
    assert breaker.failures == 0
    assert breaker.allow(now=2.0)


def test_half_open_failure_reopens_immediately():
    breaker = CircuitBreaker(failure_threshold=3, cooldown_s=1.0)
    breaker.record_failure(now=0.0)
    breaker.record_failure(now=0.1)
    breaker.record_failure(now=0.2)
    breaker.allow(now=2.0)

    breaker.record_failure(now=2.5)

    assert breaker.state is CircuitState.OPEN
    assert not breaker.allow(now=2.6)


def test_breaker_validation():
    with pytest.raises(ValueError):
        CircuitBreaker(failure_threshold=0)
    with pytest.raises(ValueError):
        CircuitBreaker(cooldown_s=0)


def test_half_open_state_admits_a_trial_when_none_is_outstanding():
    breaker = CircuitBreaker(failure_threshold=1, cooldown_s=1.0)
    breaker.state = CircuitState.HALF_OPEN
    breaker.half_open_trial = False

    assert breaker.allow(now=0.0) is True
    assert breaker.allow(now=0.0) is False
