"""Regression gate: fixed denominator, hard gates, honest statistics."""

from adf.evaluation.regression import ArmResult, RegressionPolicy, compare

POLICY = RegressionPolicy(
    min_effect_size=0.20, max_cost_increase_pct=0.15, min_cases_for_inference=30
)


def arm(
    label="baseline",
    eligible=40,
    passed=20,
    inconclusive=0,
    cost=2.0,
    security=1.0,
    authorization=1.0,
    completeness=0.95,
):
    return ArmResult(
        label=label,
        cases_eligible=eligible,
        cases_passed=passed,
        cases_inconclusive=inconclusive,
        cost_usd=cost,
        security_gate_pass_rate=security,
        authorization_gate_pass_rate=authorization,
        evidence_completeness=completeness,
    )


def test_clear_improvement_passes_and_is_not_exploratory():
    report = compare(arm(), arm(label="candidate", passed=30), POLICY)

    assert report.passed is True
    assert report.exploratory is False
    assert report.blocks == ()
    assert report.metrics["relative_improvement"] > 0.2


def test_smaller_denominator_blocks_even_with_better_rate():
    report = compare(arm(), arm(label="candidate", eligible=20, passed=20), POLICY)

    assert report.passed is False
    assert "benchmark denominator changed" in report.blocks


def test_security_regression_blocks_a_quality_gain():
    report = compare(arm(), arm(label="candidate", passed=38, security=0.9), POLICY)

    assert report.passed is False
    assert "security hard-gate regression" in report.blocks


def test_authorization_regression_blocks():
    report = compare(
        arm(), arm(label="candidate", passed=38, authorization=0.95), POLICY
    )

    assert "authorization hard-gate regression" in report.blocks


def test_evidence_completeness_regression_blocks():
    report = compare(arm(), arm(label="candidate", passed=38, completeness=0.8), POLICY)

    assert "evidence completeness regression" in report.blocks


def test_cost_ceiling_breach_blocks():
    report = compare(arm(cost=2.0), arm(label="candidate", passed=30, cost=4.0), POLICY)

    assert report.passed is False
    assert any("cost per accepted task increased" in b for b in report.blocks)


def test_inconclusive_cases_block_a_pass():
    report = compare(
        arm(),
        arm(label="candidate", passed=30, inconclusive=2),
        POLICY,
    )

    assert report.passed is False
    assert any("inconclusive" in b for b in report.blocks)


def test_improvement_below_effect_size_fails():
    report = compare(arm(), arm(label="candidate", passed=22), POLICY)

    assert report.passed is False
    assert any("below" in r for r in report.reasons)


def test_small_sample_is_exploratory():
    report = compare(
        arm(eligible=10, passed=5),
        arm(label="candidate", eligible=10, passed=8),
        POLICY,
    )

    assert report.exploratory is True
    assert any("exploratory" in r for r in report.reasons)


def test_missing_cost_is_not_an_improvement():
    report = compare(
        arm(cost=None), arm(label="candidate", passed=30, cost=None), POLICY
    )

    assert any("candidate cost not measured" in r for r in report.reasons)


def test_missing_acceptance_measurement_blocks():
    report = compare(
        arm(eligible=0, passed=0), arm(label="candidate", eligible=0, passed=0), POLICY
    )

    assert report.passed is False
    assert "missing acceptance measurement" in report.blocks
