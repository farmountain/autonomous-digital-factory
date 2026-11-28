"""W6-D5 — strategy learning only from qualified outcomes."""

from __future__ import annotations

import pytest

from adf.learning.strategy import ContextualBandit, StrategyOutcome


def outcome(arm: str, accepted: bool, *, verified: bool = True, evidence: bool = True):
    return StrategyOutcome(
        arm=arm,
        accepted=accepted,
        verified=verified,
        evidence_complete=evidence,
    )


def test_unseen_arms_are_explored_deterministically():
    bandit = ContextualBandit(arms=("no_plan", "freeform", "dag"))
    assert bandit.select("ctx") == "dag"
    bandit.update("ctx", outcome("dag", True))
    assert bandit.select("ctx") == "freeform"


def test_replay_converges_to_the_better_arm():
    bandit = ContextualBandit(arms=("no_plan", "dag"))
    bandit.update("ctx", outcome("no_plan", False))
    bandit.update("ctx", outcome("dag", True))
    for _ in range(60):
        bandit.update("ctx", outcome("no_plan", False))
        bandit.update("ctx", outcome("dag", True))
    chosen = bandit.select("ctx")
    assert chosen == "dag"
    stats = bandit.stats("ctx")
    assert stats["dag"]["mean"] == 1.0
    assert stats["no_plan"]["mean"] == 0.0


def test_cost_is_recorded_and_absent_cost_stays_none():
    bandit = ContextualBandit(arms=("dag",))
    bandit.update("ctx", StrategyOutcome("dag", True, True, True, cost_usd=0.25))
    bandit.update("ctx", StrategyOutcome("dag", True, True, True))
    assert bandit.stats("ctx")["dag"]["cost_total"] == 0.25


def test_negative_agent_self_report_cannot_update_the_bandit():
    bandit = ContextualBandit(arms=("dag",))
    with pytest.raises(ValueError, match="not independently verified"):
        bandit.update("ctx", outcome("dag", True, verified=False))
    with pytest.raises(ValueError, match="not independently verified"):
        bandit.update("ctx", outcome("dag", True, evidence=False))
    assert bandit.stats("ctx")["dag"]["pulls"] == 0


def test_negative_unknown_arm_and_empty_arm_set_are_rejected():
    bandit = ContextualBandit(arms=("dag",))
    with pytest.raises(ValueError, match="unknown arm"):
        bandit.update("ctx", outcome("freeform", True))
    with pytest.raises(ValueError, match="at least one arm"):
        ContextualBandit(arms=())
