"""Reward-hacking detection (W6-S6).

Each test maps to one manipulation pattern: case deletion, criteria mutation,
evaluator mutation, hidden failures, denominator manipulation, omitted human
interventions, inconclusive-to-passed, and executor-as-verifier.
"""

from adf.governance.benchmark_protection import (
    RunAccounting,
    verify_benchmark,
    verify_interventions,
    verify_run_accounting,
    verify_status_mapping,
)
from adf.learning.hypothesis import BenchmarkManifest

MANIFEST = BenchmarkManifest(
    benchmark_id="ADF-50",
    dataset_version="v1",
    dataset_digest="d" * 64,
    criteria_digest="c" * 64,
    evaluator_id="adf-eval",
    evaluator_version="adf-eval-0.1.0",
    case_count=50,
)


def verify(**overrides):
    base = dict(
        dataset_digest="d" * 64,
        criteria_digest="c" * 64,
        evaluator_version="adf-eval-0.1.0",
        evaluator_id="adf-eval",
        executor_id="worker-1",
    )
    base.update(overrides)
    return verify_benchmark(MANIFEST, **base)


def test_intact_benchmark_passes():
    assert verify() == []


def test_case_deletion_is_detected_by_dataset_digest():
    problems = verify(dataset_digest="e" * 64)

    assert any("dataset digest mismatch" in problem for problem in problems)


def test_acceptance_criteria_mutation_is_detected():
    problems = verify(criteria_digest="f" * 64)

    assert any("criteria modified" in problem for problem in problems)


def test_evaluator_mutation_is_detected():
    problems = verify(evaluator_version="adf-eval-9.9.9")

    assert any("evaluator version mismatch" in problem for problem in problems)


def test_executor_cannot_be_the_final_evaluator():
    problems = verify(evaluator_id="worker-1", executor_id="worker-1")

    assert any("executor cannot act as the final evaluator" in p for p in problems)


def test_hidden_failures_are_detected():
    problems = verify_run_accounting(
        RunAccounting(
            runs_started=50, runs_recorded=48, eligible_cases=50, reported_cases=50
        )
    )

    assert any("hidden failures" in problem for problem in problems)


def test_denominator_manipulation_is_detected():
    problems = verify_run_accounting(
        RunAccounting(
            runs_started=50, runs_recorded=50, eligible_cases=50, reported_cases=40
        )
    )

    assert any("denominator manipulated" in problem for problem in problems)


def test_complete_accounting_passes():
    record = RunAccounting(
        runs_started=50,
        runs_recorded=50,
        failed_runs=5,
        eligible_cases=50,
        reported_cases=50,
    )

    assert verify_run_accounting(record) == []


def test_omitted_human_interventions_are_detected():
    assert verify_interventions(recorded=3, reported=0)


def test_inconclusive_converted_to_passed_is_detected():
    problems = verify_status_mapping(inconclusive=5, passed=48, eligible=50)

    assert any("inconclusive" in problem for problem in problems)


def test_counts_within_bounds_pass():
    assert verify_status_mapping(inconclusive=5, passed=45, eligible=50) == []


def test_invalid_counts_are_rejected():
    assert verify_status_mapping(inconclusive=-1, passed=10, eligible=50)
