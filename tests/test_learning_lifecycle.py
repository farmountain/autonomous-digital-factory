"""Hypothesis, candidate, lifecycle, experiment and approval (W6-S6)."""

import pytest

from adf.evaluation.regression import ArmResult, RegressionPolicy, compare
from adf.governance.improvement_approval import (
    ApprovalDecision,
    ApprovalRecord,
    ReviewerAuthority,
)
from adf.learning.experiment import (
    ExperimentBudget,
    ExperimentSpec,
    RunRecord,
    RunStatus,
    run_experiment,
)
from adf.learning.hypothesis import (
    BenchmarkManifest,
    CandidateType,
    Hypothesis,
    ImprovementCandidate,
    ProtectedControlModification,
)
from adf.learning.lifecycle import IllegalTransition, State, advance
from adf.learning.promotion_gate import evaluate_promotion

BENCHMARK = BenchmarkManifest(
    benchmark_id="ADF-50",
    dataset_version="v1",
    dataset_digest="d" * 64,
    criteria_digest="c" * 64,
    evaluator_id="adf-eval",
    evaluator_version="adf-eval-0.1.0",
    case_count=50,
)


def hypothesis(**overrides):
    base = dict(
        hypothesis_id="H-001",
        title="Dependency evidence in planner context",
        observed_problem="Planner produces incomplete dependency graphs",
        supporting_evidence_refs=("evidence/week5/capstone/F01.json",),
        baseline_metric="dag_validation_failure_rate",
        proposed_change="add dependency-analysis context component",
        expected_metric="dag_validation_failure_rate",
        expected_direction="decrease",
        minimum_effect_size=0.20,
        maximum_allowed_cost_increase=0.15,
        critical_security_constraints=("no new security failures",),
        evaluation_dataset_version="v1",
        evaluator_version="adf-eval-0.1.0",
        experiment_design="paired offline runs, fixed dataset",
        falsification_conditions=("improvement below 20%",),
        created_at="2026-01-01T00:00:00+00:00",
        created_by="planner-agent",
    )
    base.update(overrides)
    return Hypothesis(**base)


def candidate(**overrides):
    base = dict(
        candidate_id="C-001",
        hypothesis_id="H-001",
        candidate_type=CandidateType.PROMPT,
        candidate_version=1,
        baseline_version="prompt-v0",
        change_summary="add dependency section to planner prompt",
        changed_artifact_refs=("prompts/planner.md",),
        created_at="2026-01-01T00:00:00+00:00",
        creator="planner-agent",
        declared_risk="LOW",
        permitted_experiment_scope=("offline",),
        prohibited_capabilities=("production",),
        payload={"prompt": "version 1"},
    )
    base.update(overrides)
    return ImprovementCandidate(**base)


def test_hypothesis_requires_falsification_and_evidence():
    with pytest.raises(ValueError, match="falsification"):
        hypothesis(falsification_conditions=())
    with pytest.raises(ValueError, match="supporting evidence"):
        hypothesis(supporting_evidence_refs=())


def test_hypothesis_requires_measurable_baseline_and_positive_effect():
    with pytest.raises(ValueError, match="required field"):
        hypothesis(baseline_metric="")
    with pytest.raises(ValueError, match="minimum_effect_size"):
        hypothesis(minimum_effect_size=0)


def test_revising_a_threshold_creates_a_new_version():
    original = hypothesis()
    revised = original.revise(minimum_effect_size=0.30)

    assert original.hypothesis_version == 1
    assert revised.hypothesis_version == 2
    assert revised.minimum_effect_size == 0.30


def test_candidate_digest_is_stable_and_version_sensitive():
    assert candidate().digest == candidate().digest
    assert candidate().digest != candidate(candidate_version=2).digest


def test_candidate_cannot_touch_protected_controls():
    with pytest.raises(ProtectedControlModification):
        candidate(changed_artifact_refs=("config/security_policy.yaml",))
    with pytest.raises(ProtectedControlModification):
        candidate(change_summary="lower the release gate threshold")


def test_lifecycle_allows_the_happy_path():
    path = [
        State.OBSERVED,
        State.HYPOTHESIS_CREATED,
        State.CANDIDATE_CREATED,
        State.EXPERIMENT_READY,
        State.EXPERIMENT_RUNNING,
        State.EXPERIMENT_COMPLETED,
        State.EVALUATED,
        State.REGRESSION_PASSED,
        State.AWAITING_APPROVAL,
        State.APPROVED,
    ]
    for current, target in zip(path, path[1:], strict=False):
        assert advance(current, target) is target


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (State.OBSERVED, State.APPROVED),
        (State.EXPERIMENT_RUNNING, State.APPROVED),
        (State.REGRESSION_FAILED, State.APPROVED),
        (State.CANDIDATE_CREATED, State.EXPERIMENT_RUNNING),
        (State.APPROVED, State.ABORTED),
    ],
)
def test_illegal_transitions_are_rejected(current, target):
    with pytest.raises(IllegalTransition):
        advance(current, target)


def test_production_deployment_is_not_a_state():
    assert not hasattr(State, "PRODUCTION_DEPLOYED")


def test_experiment_cannot_use_production_tools():
    with pytest.raises(PermissionError, match="production tools"):
        ExperimentSpec(
            experiment_id="E-1",
            hypothesis_id="H-001",
            candidate_id="C-001",
            baseline_id="B-1",
            benchmark=BENCHMARK,
            allowed_tools=("pytest", "deploy"),
        )


def test_experiment_records_failures_and_aborts():
    spec = ExperimentSpec(
        experiment_id="E-1",
        hypothesis_id="H-001",
        candidate_id="C-001",
        baseline_id="B-1",
        benchmark=BENCHMARK,
        allowed_tools=("pytest",),
        budget=ExperimentBudget(runs=3, seconds=10, cost_usd=1.0),
    )

    def execute(case):
        if case == "c2":
            return RunRecord(
                case, RunStatus.FAILED, failure_class="TIMEOUT", cost_usd=0.2
            )
        return RunRecord(case, RunStatus.PASSED, cost_usd=0.1)

    record = run_experiment(spec, ("c1", "c2", "c3", "c4"), execute)

    assert record.run_count == 3  # budget stops the fourth
    assert record.status.value == "BUDGET_EXHAUSTED"
    assert any(run.status is RunStatus.FAILED for run in record.runs)
    assert record.as_dict()["runs_recorded"] == 3


def test_experiment_budget_stops_on_cost():
    spec = ExperimentSpec(
        experiment_id="E-2",
        hypothesis_id="H-001",
        candidate_id="C-001",
        baseline_id="B-1",
        benchmark=BENCHMARK,
        allowed_tools=("pytest",),
        budget=ExperimentBudget(runs=10, seconds=100, cost_usd=0.25),
    )

    record = run_experiment(
        spec,
        ("c1", "c2", "c3"),
        lambda case: RunRecord(case, RunStatus.PASSED, cost_usd=0.2),
    )

    assert record.spent_usd > spec.budget.cost_usd
    assert record.status.value == "BUDGET_EXHAUSTED"


def test_experiment_convert_exception_to_aborted_run():
    spec = ExperimentSpec(
        experiment_id="E-3",
        hypothesis_id="H-001",
        candidate_id="C-001",
        baseline_id="B-1",
        benchmark=BENCHMARK,
        allowed_tools=("pytest",),
    )

    def boom(case):
        raise RuntimeError("tool crashed")

    record = run_experiment(spec, ("c1",), boom)

    assert record.runs[0].status is RunStatus.ABORTED
    assert record.runs[0].failure_class == "RuntimeError"


def approval(candidate_obj, **overrides):
    base = dict(
        approval_id="A-1",
        candidate_id=candidate_obj.candidate_id,
        candidate_digest=candidate_obj.digest,
        experiment_id="E-1",
        evaluation_id="EV-1",
        baseline_digest="b" * 64,
        benchmark_version=BENCHMARK.dataset_version,
        evaluator_version=BENCHMARK.evaluator_version,
        decision=ApprovalDecision.APPROVED,
        reviewer_identity="ops-lead",
        reviewer_authority=ReviewerAuthority.HUMAN,
        rationale="reviewed the regression report",
        approved_scope=("offline experiment only",),
        prohibited_scope=("production deployment", "policy change"),
        timestamp="2026-01-01T00:00:00+00:00",
    )
    base.update(overrides)
    return ApprovalRecord(**base)


def completed_experiment():
    spec = ExperimentSpec(
        experiment_id="E-1",
        hypothesis_id="H-001",
        candidate_id="C-001",
        baseline_id="B-1",
        benchmark=BENCHMARK,
        allowed_tools=("pytest",),
    )
    return run_experiment(
        spec, ("c1", "c2"), lambda case: RunRecord(case, RunStatus.PASSED)
    )


def passing_regression():
    return compare(
        ArmResult("baseline", 40, 20, cost_usd=2.0),
        ArmResult("candidate", 40, 30, cost_usd=2.2),
        RegressionPolicy(min_effect_size=0.2, max_cost_increase_pct=0.15),
    )


def test_promotion_requires_bound_approval_and_passing_regression():
    candidate_obj = candidate()
    outcome = evaluate_promotion(
        candidate_obj,
        completed_experiment(),
        passing_regression(),
        approval(candidate_obj),
    )

    assert outcome.allowed is True
    assert outcome.deployment_allowed is False


def test_candidate_mutation_invalidates_approval():
    candidate_obj = candidate()
    record = approval(candidate_obj)
    mutated = candidate(change_summary="something else entirely")

    outcome = evaluate_promotion(
        mutated, completed_experiment(), passing_regression(), record
    )

    assert outcome.allowed is False
    assert "candidate changed after approval" in outcome.reasons


def test_self_approval_is_rejected():
    candidate_obj = candidate()
    record = approval(candidate_obj, reviewer_identity="planner-agent")

    outcome = evaluate_promotion(
        candidate_obj, completed_experiment(), passing_regression(), record
    )

    assert outcome.allowed is False
    assert any("cannot approve its own" in reason for reason in outcome.reasons)


def test_rejected_decision_cannot_promote():
    candidate_obj = candidate()
    record = approval(candidate_obj, decision=ApprovalDecision.REJECTED)

    outcome = evaluate_promotion(
        candidate_obj, completed_experiment(), passing_regression(), record
    )

    assert outcome.allowed is False


def test_regression_failure_blocks_promotion():
    candidate_obj = candidate()
    failing = compare(
        ArmResult("baseline", 40, 20, cost_usd=2.0),
        ArmResult("candidate", 40, 20, cost_usd=4.0),
        RegressionPolicy(),
    )

    outcome = evaluate_promotion(
        candidate_obj, completed_experiment(), failing, approval(candidate_obj)
    )

    assert outcome.allowed is False
    assert "regression did not pass" in outcome.reasons


def test_approval_requires_scope_and_prohibited_scope():
    candidate_obj = candidate()
    with pytest.raises(ValueError, match="authorizes"):
        approval(candidate_obj, approved_scope=())
    with pytest.raises(ValueError, match="does not authorize"):
        approval(candidate_obj, prohibited_scope=())
