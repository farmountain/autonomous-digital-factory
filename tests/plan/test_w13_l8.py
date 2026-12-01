"""W13-L8 — bounded recovery loop."""

from __future__ import annotations

import pytest

from adf.cec.recovery import RecoveryLoop, RecoveryStatus


def test_success_first_attempt():
    loop = RecoveryLoop()
    assert loop.run(lambda: True, verify=lambda: True) is RecoveryStatus.SUCCEEDED
    assert loop.state["attempt"] == 1


def test_repair_then_success_is_bounded():
    calls = {"n": 0}

    def action() -> bool:
        calls["n"] += 1
        return calls["n"] >= 2

    loop = RecoveryLoop()
    assert loop.run(action, verify=lambda: True) is RecoveryStatus.SUCCEEDED
    assert "repair" in loop.history


def test_negative_budget_exhaustion_escalates_without_looping():
    loop = RecoveryLoop(max_attempts=2, max_repairs=1)
    assert loop.run(lambda: False, verify=lambda: False) is RecoveryStatus.HUMAN_REVIEW
    assert loop.history[-1] == "escalated"
    assert len([item for item in loop.history if item.startswith("attempt")]) == 2


def test_negative_verification_failure_counts_even_when_action_succeeds():
    loop = RecoveryLoop(max_attempts=1, max_repairs=0)
    assert loop.run(lambda: True, verify=lambda: False) is RecoveryStatus.HUMAN_REVIEW


def test_negative_invalid_budget_is_rejected():
    with pytest.raises(ValueError, match="invalid"):
        RecoveryLoop(max_attempts=0).run(lambda: True, verify=lambda: True)
