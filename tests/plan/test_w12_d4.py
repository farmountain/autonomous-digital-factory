"""W12-D4 — pre-registered causal evaluation."""

from __future__ import annotations

import pytest

from adf.optimization.causal import CausalRegistry, ExperimentSpec
from adf.outcomes.attribution import (
    AttributionResult,
    ClaimLevel,
    difference_in_differences,
)


def spec(**overrides) -> ExperimentSpec:
    base = dict(
        experiment_id="exp-1",
        hypothesis="constraint optimization reduces delivery time",
        metric="median delivery hours",
        minimum_sample=30,
        treatment="optimizer",
        control="rule-based",
        pre_registered_at="2026-01-01T00:00:00+00:00",
    )
    base.update(overrides)
    return ExperimentSpec(**base)


def registry() -> CausalRegistry:
    item = CausalRegistry()
    item.register(spec())
    return item


def test_registered_experiment_with_enough_sample_can_be_causal():
    result = difference_in_differences(48, 30, 46, 44)
    verdict = registry().evaluate("exp-1", result=result, sample_size=50)
    assert verdict.status == "CAUSAL"
    assert verdict.claim_level is ClaimLevel.CAUSAL


def test_negative_small_sample_is_inconclusive():
    result = difference_in_differences(48, 30, 46, 44)
    verdict = registry().evaluate("exp-1", result=result, sample_size=5)
    assert verdict.status == "INCONCLUSIVE"
    assert verdict.claim_level is None


def test_negative_failed_parallel_trends_downgrades_to_association():
    result = difference_in_differences(
        48,
        12,
        46,
        40,
        treatment_series=[48, 40, 12],
        control_series=[46, 44, 40],
    )
    verdict = registry().evaluate("exp-1", result=result, sample_size=50)
    assert verdict.status == "ASSOCIATION_ONLY"
    assert verdict.claim_level is ClaimLevel.ASSOCIATION


def test_negative_unregistered_or_duplicate_experiment_is_rejected():
    with pytest.raises(ValueError, match="unregistered"):
        registry().evaluate(
            "exp-x",
            result=AttributionResult("did", 1.0, ClaimLevel.ASSOCIATION, (), True),
            sample_size=50,
        )
    with pytest.raises(ValueError, match="already registered"):
        registry().register(spec())
