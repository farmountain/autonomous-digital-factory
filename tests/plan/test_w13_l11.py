"""W13-L11 — token efficiency and compression survival."""

from __future__ import annotations

import pytest

from adf.cec.token import ABComparison, Efficiency, compression_preserves


def test_efficiency_is_capabilities_per_token_not_tokens_saved():
    low = Efficiency(1000, 1000, 2)
    high = Efficiency(1000, 1000, 4)
    assert high.per_1k_tokens > low.per_1k_tokens
    assert ABComparison(low, high).improvement == 1.0


def test_compression_preserves_engineering_state():
    state = {
        "task_id": "T1",
        "constraints": ("c",),
        "failed_tests": ["t"],
        "next_action": "repair",
    }
    ok, reasons = compression_preserves(state, dict(state))
    assert ok is True and reasons == ()


def test_negative_lost_constraint_after_compression_is_detected():
    before = {
        "task_id": "T1",
        "constraints": ("c",),
        "failed_tests": ["t"],
        "next_action": "repair",
    }
    after = {
        "task_id": "T1",
        "constraints": (),
        "failed_tests": [],
        "next_action": "repair",
    }
    ok, reasons = compression_preserves(before, after)
    assert ok is False
    assert any("constraints" in reason for reason in reasons)


def test_negative_invalid_counts_are_rejected():
    with pytest.raises(ValueError, match="negative"):
        Efficiency(-1, 10, 1)
