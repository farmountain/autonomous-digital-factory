"""W6-D6 — G11 silent-capability-loss gate and G12 authorization binding."""

from __future__ import annotations

from adf.evaluation.regression import ArmResult, compare
from adf.governance.improvement_approval import (
    ApprovalDecision,
    ApprovalRecord,
    ReviewerAuthority,
    is_self_approval,
)
from adf.learning.experiment import (
    ExperimentBudget,
    ExperimentRecord,
    ExperimentSpec,
    RunRecord,
    RunStatus,
)
from adf.learning.hypothesis import (
    BenchmarkManifest,
    CandidateType,
    ImprovementCandidate,
)
from adf.learning.promotion_gate import evaluate_promotion


def arm(passed: range, *, eligible: range | None = None, **overrides) -> ArmResult:
    eligible = eligible or range(1, 41)
    base = dict(
        label="arm",
        cases_eligible=len(list(eligible)),
        cases_passed=len(list(passed)),
        passed_case_ids=frozenset(f"c{i}" for i in passed),
        eligible_case_ids=frozenset(f"c{i}" for i in eligible),
    )
    base.update(overrides)
    return ArmResult(**base)


def test_improvement_without_capability_loss_passes():
    baseline = arm(range(1, 21))
    candidate = arm(range(1, 33))
    report = compare(baseline, candidate)
    assert report.passed is True
    assert not report.blocks


def test_negative_aggregate_gain_with_silent_case_loss_is_blocked():
    baseline = arm(range(1, 21))
    candidate = arm(range(2, 34))  # c1 lost, aggregate still improves
    report = compare(baseline, candidate)
    assert report.passed is False
    assert any(
        "silent capability loss" in block and "c1" in block for block in report.blocks
    )
    assert report.metrics["relative_improvement"] > 0.2


def test_negative_candidate_cannot_add_cases_outside_the_baseline():
    baseline = arm(range(1, 21))
    candidate = arm(range(1, 21), eligible=range(1, 42))
    report = compare(baseline, candidate)
    assert report.passed is False
    assert any("added cases outside" in block for block in report.blocks)


def test_negative_security_gate_regression_blocks_even_with_gain():
    baseline = arm(range(1, 21))
    candidate = arm(range(1, 33), security_gate_pass_rate=0.9)
    report = compare(baseline, candidate)
    assert report.passed is False
    assert "security hard-gate regression" in report.blocks


def _candidate_and_approval():
    candidate = ImprovementCandidate(
        candidate_id="c1",
        hypothesis_id="h1",
        candidate_type=CandidateType.PROMPT,
        candidate_version=2,
        baseline_version="v1",
        change_summary="make dependencies explicit in the planner prompt",
        changed_artifact_refs=("prompts/planner.md",),
        created_at="2026-01-01T00:00:00+00:00",
        creator="agent-1",
        declared_risk="low",
        permitted_experiment_scope=("benchmark",),
        prohibited_capabilities=("production",),
    )
    benchmark = BenchmarkManifest(
        benchmark_id="adf-50",
        dataset_version="1.0.0",
        dataset_digest="d" * 32,
        criteria_digest="c" * 32,
        evaluator_id="adf-eval",
        evaluator_version="adf-eval-0.1.0",
        case_count=50,
    )
    spec = ExperimentSpec(
        experiment_id="exp-1",
        hypothesis_id="h1",
        candidate_id="c1",
        baseline_id="b1",
        benchmark=benchmark,
        allowed_tools=("local_shell",),
        budget=ExperimentBudget(runs=1, seconds=10, cost_usd=0.01),
    )
    experiment = ExperimentRecord(
        spec=spec,
        runs=[RunRecord(case_id="c1", status=RunStatus.PASSED)],
    )
    approval = ApprovalRecord(
        approval_id="a1",
        candidate_id="c1",
        candidate_digest=candidate.digest,
        experiment_id="exp-1",
        evaluation_id="eval-1",
        baseline_digest="b" * 32,
        benchmark_version="1.0.0",
        evaluator_version="adf-eval-0.1.0",
        decision=ApprovalDecision.APPROVED,
        reviewer_identity="human-1",
        reviewer_authority=ReviewerAuthority.HUMAN,
        rationale="reviewed the evidence",
        approved_scope=("adopt candidate",),
        prohibited_scope=("deployment",),
        timestamp="2026-01-02T00:00:00+00:00",
    )
    return candidate, experiment, approval


def test_negative_approval_is_provenance_bound_and_self_approval_is_flagged():
    candidate, experiment, approval = _candidate_and_approval()
    assert approval.binds(candidate, experiment, "1.0.0", "adf-eval-0.1.0") == []
    changed = ImprovementCandidate(**{**candidate.__dict__, "candidate_version": 3})
    assert "candidate changed after approval" in approval.binds(
        changed, experiment, "1.0.0", "adf-eval-0.1.0"
    )
    assert is_self_approval(approval, "agent-1") is False
    assert is_self_approval(approval, "human-1") is True


def test_negative_promotion_never_authorizes_deployment():
    candidate, experiment, approval = _candidate_and_approval()
    regression = compare(arm(range(1, 21)), arm(range(1, 33)))
    allowed = evaluate_promotion(candidate, experiment, regression, approval)
    assert allowed.allowed is True
    assert allowed.deployment_allowed is False

    failed = compare(arm(range(1, 21)), arm(range(2, 34)))
    blocked = evaluate_promotion(candidate, experiment, failed, approval)
    assert blocked.allowed is False
    assert blocked.deployment_allowed is False
    assert any("regression did not pass" in reason for reason in blocked.reasons)
