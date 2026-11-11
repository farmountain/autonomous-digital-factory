"""Edge cases for the Session 6 contracts (approval binding, budgets, store)."""

import pytest

from adf.evaluation.engine import evaluate_dict
from adf.evaluation.evidence_reader import EvidenceError, read_evidence
from adf.evaluation.regression import ArmResult, RegressionPolicy, compare
from adf.evaluation.store import EvaluationStore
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
)
from adf.learning.promotion_gate import evaluate_promotion

BENCH = BenchmarkManifest(
    "B", "v1", "d" * 64, "c" * 64, "adf-eval", "adf-eval-0.1.0", 10
)


def hyp(**kw):
    base = dict(
        hypothesis_id="H",
        title="t",
        observed_problem="p",
        supporting_evidence_refs=("e.json",),
        baseline_metric="m",
        proposed_change="c",
        expected_metric="m",
        expected_direction="decrease",
        minimum_effect_size=0.1,
        maximum_allowed_cost_increase=0.1,
        critical_security_constraints=("x",),
        evaluation_dataset_version="v1",
        evaluator_version="adf-eval-0.1.0",
        experiment_design="d",
        falsification_conditions=("f",),
        created_at="t",
        created_by="agent",
    )
    base.update(kw)
    return Hypothesis(**base)


def cand(**kw):
    base = dict(
        candidate_id="C",
        hypothesis_id="H",
        candidate_type=CandidateType.PROMPT,
        candidate_version=1,
        baseline_version="v0",
        change_summary="s",
        changed_artifact_refs=("prompts/p.md",),
        created_at="t",
        creator="agent",
        declared_risk="LOW",
        permitted_experiment_scope=("offline",),
        prohibited_capabilities=("production",),
    )
    base.update(kw)
    return ImprovementCandidate(**base)


def approval_for(c, **kw):
    base = dict(
        approval_id="A",
        candidate_id=c.candidate_id,
        candidate_digest=c.digest,
        experiment_id="E",
        evaluation_id="EV",
        baseline_digest="b" * 64,
        benchmark_version="v1",
        evaluator_version="adf-eval-0.1.0",
        decision=ApprovalDecision.APPROVED,
        reviewer_identity="ops",
        reviewer_authority=ReviewerAuthority.HUMAN,
        rationale="ok",
        approved_scope=("offline",),
        prohibited_scope=("production",),
        timestamp="t",
    )
    base.update(kw)
    return ApprovalRecord(**base)


def experiment():
    spec = ExperimentSpec("E", "H", "C", "B", BENCH, ("pytest",))
    return run_experiment(spec, ("c1",), lambda case: RunRecord(case, RunStatus.PASSED))


def regression():
    return compare(
        ArmResult("b", 10, 5, cost_usd=1.0),
        ArmResult("c", 10, 8, cost_usd=1.0),
        RegressionPolicy(),
    )


def test_approval_benchmark_version_mismatch_blocks():
    c = cand()
    outcome = evaluate_promotion(
        c, experiment(), regression(), approval_for(c, benchmark_version="v2")
    )

    assert outcome.allowed is False
    assert any("benchmark version mismatch" in r for r in outcome.reasons)


def test_approval_evaluator_mismatch_blocks():
    c = cand()
    outcome = evaluate_promotion(
        c, experiment(), regression(), approval_for(c, evaluator_version="x")
    )

    assert any("evaluator version mismatch" in r for r in outcome.reasons)


def test_approval_experiment_mismatch_blocks():
    c = cand()
    outcome = evaluate_promotion(
        c, experiment(), regression(), approval_for(c, experiment_id="E-9")
    )

    assert any("different experiment" in r for r in outcome.reasons)


def test_unauthorized_reviewer_authority_blocks():
    c = cand()
    record = approval_for(c)
    record = ApprovalRecord(
        **{**record.__dict__, "reviewer_authority": ReviewerAuthority.HUMAN}
    )
    outcome = evaluate_promotion(
        c,
        experiment(),
        regression(),
        record,
        reviewer_authority_allowed=("POLICY_SERVICE",),
    )

    assert any("lacks promotion authority" in r for r in outcome.reasons)


def test_incomplete_experiment_cannot_promote():
    c = cand()
    spec = ExperimentSpec(
        "E",
        "H",
        "C",
        "B",
        BENCH,
        ("pytest",),
        budget=ExperimentBudget(runs=1, seconds=1, cost_usd=1),
    )
    record = run_experiment(
        spec, ("c1", "c2"), lambda case: RunRecord(case, RunStatus.PASSED)
    )

    outcome = evaluate_promotion(c, record, regression(), approval_for(c))

    assert outcome.allowed is False


def test_hypothesis_rejects_unknown_direction_and_negative_cost():
    with pytest.raises(ValueError, match="expected_direction"):
        hyp(expected_direction="sideways")
    with pytest.raises(ValueError, match="maximum_allowed_cost_increase"):
        hyp(maximum_allowed_cost_increase=-0.1)


def test_candidate_requires_artifacts():
    with pytest.raises(ValueError, match="artifacts"):
        cand(changed_artifact_refs=())


def test_budget_validation():
    with pytest.raises(ValueError):
        ExperimentBudget(runs=0)
    with pytest.raises(ValueError):
        ExperimentBudget(seconds=0)


def test_store_lists_run_results_and_closes(tmp_path):
    store = EvaluationStore(tmp_path / "s.db")
    result = evaluate_dict(
        {
            "schema_version": "1.0",
            "run_id": "R",
            "workflow_id": "W",
            "tasks": [],
            "verification": {"ok": True},
        }
    )
    store.save(result)

    assert store.run_results("R")
    store.close()


def test_reader_rejects_non_object_json(tmp_path):
    path = tmp_path / "e.json"
    path.write_text("[]")

    with pytest.raises(EvidenceError, match="JSON object"):
        read_evidence(path)
