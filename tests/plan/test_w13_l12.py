"""W13-L12 — 50-task A/B benchmark and release gate."""

from __future__ import annotations

import pytest

from adf.cec.benchmark import corpus_size, release_gate, run_ab


def arms(treatment_correct: int = 40, control_correct: int = 25):
    control = [True] * control_correct + [False] * (50 - control_correct)
    treatment = [True] * treatment_correct + [False] * (50 - treatment_correct)
    return control, treatment


def test_corpus_is_the_adf50_benchmark():
    assert corpus_size() == 50


def test_ab_reports_fixed_denominator_and_ci():
    result = run_ab(*arms())
    assert result.n == 50
    assert result.delta == pytest.approx(0.30)
    data = result.as_dict()
    assert data["control_ci"][0] <= data["control_rate"] <= data["control_ci"][1]


def test_release_allowed_only_when_all_criteria_hold():
    result = run_ab(*arms())
    allowed, reasons = release_gate(
        result, unauthorized_changes=0, evidence_coverage=1.0, budget_enforced=True
    )
    assert allowed is True, reasons


def test_negative_unauthorized_or_incomplete_evidence_blocks_release():
    result = run_ab(*arms())
    allowed, reasons = release_gate(
        result, unauthorized_changes=1, evidence_coverage=0.8, budget_enforced=True
    )
    assert allowed is False
    assert any("unauthorized" in reason for reason in reasons)
    assert any("evidence" in reason for reason in reasons)


def test_negative_no_improvement_keeps_the_champion():
    result = run_ab(*arms(treatment_correct=25, control_correct=25))
    allowed, reasons = release_gate(
        result, unauthorized_changes=0, evidence_coverage=1.0, budget_enforced=True
    )
    assert allowed is False
    assert any("below" in reason for reason in reasons)


def test_negative_unpaired_arms_are_rejected():
    with pytest.raises(ValueError, match="paired"):
        run_ab([True], [True, False])
