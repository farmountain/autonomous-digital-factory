"""W9-D1 — outcome vs output, contract validity, evidence-gated acceptance."""

from __future__ import annotations

import pytest

from adf.outcomes import (
    Direction,
    OutcomeContract,
    OutcomeStatus,
    SuccessLevel,
    assess,
)


def contract(**overrides) -> OutcomeContract:
    base = dict(
        contract_id="oc-1",
        kpi_id="invoice-cycle-time",
        unit="hours",
        direction=Direction.DECREASE,
        baseline=48.0,
        target=24.0,
        minimum_effect=8.0,
        window_start="2026-01-01T00:00:00+00:00",
        window_end="2026-03-01T00:00:00+00:00",
        measurement_source="erp:invoice-events",
    )
    base.update(overrides)
    return OutcomeContract(**base)


def test_success_levels_are_distinct():
    assert SuccessLevel.OUTPUT != SuccessLevel.OUTCOME
    assert SuccessLevel.BUSINESS_VALUE.value == "BUSINESS_VALUE"


def test_improvement_meeting_the_threshold_is_accepted():
    result = assess(contract(), 30.0, evidence_refs=("ev-1",))
    assert result.status is OutcomeStatus.ACCEPTED
    assert result.effect == -18.0


def test_improvement_below_the_threshold_is_rejected():
    result = assess(contract(), 44.0, evidence_refs=("ev-1",))
    assert result.status is OutcomeStatus.REJECTED
    assert "below minimum" in result.reasons[0]


def test_negative_missing_measurement_or_evidence_is_not_verified():
    missing = assess(contract(), None, evidence_refs=("ev-1",))
    assert missing.status is OutcomeStatus.NOT_VERIFIED
    no_evidence = assess(contract(), 30.0, evidence_refs=())
    assert no_evidence.status is OutcomeStatus.NOT_VERIFIED


def test_negative_contract_direction_must_match_baseline_and_target():
    with pytest.raises(ValueError, match="target < baseline"):
        contract(target=50.0)
    with pytest.raises(ValueError, match="target > baseline"):
        contract(direction=Direction.INCREASE)


def test_negative_bad_window_and_version_are_rejected():
    with pytest.raises(ValueError, match="precede"):
        contract(window_end="2025-12-01T00:00:00+00:00")
    with pytest.raises(ValueError, match="MAJOR.MINOR.PATCH"):
        contract(version="1.0")
