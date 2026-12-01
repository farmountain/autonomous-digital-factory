"""W9-D5 — attribution math and claim-level discipline."""

from __future__ import annotations

import pytest

from adf.outcomes.attribution import (
    ClaimLevel,
    before_after,
    difference_in_differences,
    parallel_trends,
)


def test_before_after_is_only_an_association():
    result = before_after(48.0, 30.0)
    assert result.effect == -18.0
    assert result.claim_level is ClaimLevel.ASSOCIATION
    assert "does not identify" in result.reasons[0]


def test_did_effect_is_net_of_the_control_group():
    result = difference_in_differences(48, 12, 46, 40)
    assert result.effect == -30.0
    assert result.claim_level is ClaimLevel.CAUSAL
    assert "parallel trends" in result.assumptions


def test_parallel_trends_downgrades_the_claim_when_it_fails():
    result = difference_in_differences(
        48,
        12,
        46,
        40,
        treatment_series=[48, 40, 12],
        control_series=[46, 44, 40],
    )
    assert result.acceptable is False
    assert result.claim_level is ClaimLevel.ASSOCIATION
    assert "parallel trends check failed" in result.reasons


def test_parallel_trends_helper_compares_slopes():
    assert parallel_trends([10, 9, 8], [20, 19, 18]) is True
    assert parallel_trends([10, 2], [20, 19]) is False


def test_negative_did_without_parallel_evidence_is_conditional():
    result = difference_in_differences(48, 12, 46, 40)
    assert any("not tested" in reason for reason in result.reasons)
    with pytest.raises(ValueError, match="two periods"):
        parallel_trends([1], [2])
