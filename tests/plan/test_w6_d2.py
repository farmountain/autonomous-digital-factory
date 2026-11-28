"""W6-D2 — ADF-50 corpus, runner, scorecard with sample size and intervals."""

from __future__ import annotations

import pytest

from adf.evaluation.benchmark import (
    ADF50_VERSION,
    Arm,
    BenchmarkDataset,
    BenchmarkTask,
    TaskOutcome,
    build_adf50,
    run_benchmark,
    wilson_interval,
)


def test_corpus_has_50_tasks_over_10_categories():
    dataset = build_adf50()
    assert len(dataset.tasks) == 50
    assert len({t.category for t in dataset.tasks}) == 10
    assert len({t.task_id for t in dataset.tasks}) == 50
    for task in dataset.tasks:
        assert len(task.acceptance_criteria) >= 2
        assert task.evidence_requirements
        assert 1 <= task.difficulty <= 5


def test_digest_is_stable_and_version_sensitive():
    a = build_adf50()
    b = build_adf50()
    assert a.digest() == b.digest()
    changed = BenchmarkDataset(
        dataset_id=a.dataset_id,
        version=ADF50_VERSION + "-next",
        tasks=a.tasks,
    )
    assert changed.digest() != a.digest()


def test_runner_scores_each_arm_with_interval_and_deltas():
    dataset = build_adf50()
    thresholds = {Arm.NO_PLAN: 0, Arm.FREEFORM_PLAN: 1, Arm.DAG_PLAN: 2}

    def runner(task: BenchmarkTask, arm: Arm) -> TaskOutcome:
        # deterministic: accept a fixed share of cases per arm
        case = dataset.tasks.index(task)
        accepted = case % 3 <= thresholds[arm]
        return TaskOutcome(
            task_id=task.task_id,
            accepted=accepted,
            cost_usd=0.01 if arm is Arm.DAG_PLAN else None,
        )

    scorecard = run_benchmark(dataset, runner)
    by_arm = {score.arm: score for score in scorecard.arms}
    assert set(by_arm) == {Arm.NO_PLAN, Arm.FREEFORM_PLAN, Arm.DAG_PLAN}
    for score in scorecard.arms:
        assert score.n == 50
        assert score.categories_seen == 10
        low, high = wilson_interval(score.accepted, score.n)
        assert 0.0 <= low <= score.acceptance_rate <= high <= 1.0
    assert by_arm[Arm.DAG_PLAN].cost_measured is True
    assert by_arm[Arm.NO_PLAN].cost_total is None
    assert set(scorecard.deltas()) == {"freeform_plan", "dag_plan"}


def test_negative_unknown_task_id_is_rejected():
    dataset = build_adf50()

    def runner(task: BenchmarkTask, arm: Arm) -> TaskOutcome:
        return TaskOutcome(task_id="NOT-IN-DATASET", accepted=True)

    with pytest.raises(ValueError, match="unknown task"):
        run_benchmark(dataset, runner, arms=(Arm.DAG_PLAN,))


def test_negative_hard_gate_failure_is_not_an_acceptance():
    dataset = build_adf50()

    def runner(task: BenchmarkTask, arm: Arm) -> TaskOutcome:
        return TaskOutcome(task_id=task.task_id, accepted=True, hard_gate_failed=True)

    scorecard = run_benchmark(dataset, runner, arms=(Arm.DAG_PLAN,))
    score = scorecard.arms[0]
    assert score.accepted == 0
    assert score.hard_gate_failures == 50
    assert score.acceptance_rate == 0.0


def test_negative_empty_dataset_and_invalid_interval_are_rejected():
    with pytest.raises(ValueError, match="at least two acceptance criteria"):
        BenchmarkTask(
            task_id="x",
            category="test_generation",
            goal="g",
            acceptance_criteria=("only one",),
            evidence_requirements=("log",),
            difficulty=1,
        )
    with pytest.raises(ValueError, match="must contain tasks"):
        BenchmarkDataset(dataset_id="d", version="1", tasks=())
    with pytest.raises(ValueError, match="n must be positive"):
        wilson_interval(0, 0)
