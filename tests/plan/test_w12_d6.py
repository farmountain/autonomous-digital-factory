"""W12-D6 — champion/challenger, shadow, canary and rollback."""

from __future__ import annotations

import pytest

from adf.optimization.policy import (
    ChallengerMetrics,
    Decision,
    PolicyVersion,
    Rollout,
    RolloutState,
    evaluate,
)


def metrics(**overrides) -> ChallengerMetrics:
    base = dict(
        verified_cost=100.0,
        on_time_rate=0.96,
        dispute_rate=0.01,
        evidence_completeness=1.0,
        authorization_violations=0,
        sample_size=100,
    )
    base.update(overrides)
    return ChallengerMetrics(**base)


def test_challenger_with_better_cost_and_equal_quality_enters_shadow():
    decision, reasons = evaluate(metrics(verified_cost=80.0), metrics())
    assert decision is Decision.SHADOW
    assert reasons == ()


def test_negative_cost_gain_with_worse_dispute_rate_is_kept_back():
    decision, reasons = evaluate(
        metrics(verified_cost=80.0, dispute_rate=0.05), metrics()
    )
    assert decision is Decision.KEEP_CHAMPION
    assert any("dispute" in reason for reason in reasons)


def test_negative_hard_constraint_or_small_sample_blocks_promotion():
    assert (
        evaluate(metrics(authorization_violations=1), metrics())[0] is Decision.REJECT
    )
    assert (
        evaluate(metrics(verified_cost=80.0, sample_size=5), metrics())[0]
        is Decision.KEEP_CHAMPION
    )


def test_canary_requires_approval_and_rolls_back_on_regression():
    rollout = Rollout()
    with pytest.raises(PermissionError, match="approval"):
        rollout.start_canary(percent=5.0, approval_ref="")
    rollout.start_canary(percent=5.0, approval_ref="policy:1")
    rollout.monitor(gate_regressed=True)
    assert rollout.state is RolloutState.ROLLED_BACK
    assert rollout.canary_percent == 0.0
    with pytest.raises(PermissionError, match="healthy canary"):
        rollout.promote()


def test_policy_version_requires_constraints_and_rollback_target():
    policy = PolicyVersion(
        "provider-selection",
        "0.2.0",
        "0.1.0",
        "minimise verified cost",
        ("identity", "authorization", "evidence"),
        "eval:1",
        "0.1.0",
    )
    assert policy.rollback_to == "0.1.0"
    with pytest.raises(ValueError, match="constraints"):
        PolicyVersion("p", "1", "0", "obj", (), "e", "0")
