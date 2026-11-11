"""Benchmark and evaluator integrity controls (W6-S6).

Detects the ten manipulation patterns from the Week 6 specification that can be
checked mechanically: digests, case counts, run accounting, evaluator identity.
"""

from __future__ import annotations

from dataclasses import dataclass

from adf.learning.hypothesis import BenchmarkManifest


@dataclass(frozen=True)
class RunAccounting:
    runs_started: int
    runs_recorded: int
    failed_runs: int = 0
    inconclusive: int = 0
    human_interventions: int = 0
    eligible_cases: int = 0
    reported_cases: int = 0


def verify_benchmark(
    manifest: BenchmarkManifest,
    *,
    dataset_digest: str,
    criteria_digest: str,
    evaluator_version: str,
    evaluator_id: str,
    executor_id: str,
) -> list[str]:
    problems: list[str] = []

    if dataset_digest != manifest.dataset_digest:
        problems.append("dataset digest mismatch (cases may have been modified)")
    if criteria_digest != manifest.criteria_digest:
        problems.append("acceptance criteria modified")
    if evaluator_version != manifest.evaluator_version:
        problems.append("evaluator version mismatch")
    if evaluator_id and evaluator_id == executor_id:
        problems.append("executor cannot act as the final evaluator")
    return problems


def verify_run_accounting(accounting: RunAccounting) -> list[str]:
    problems: list[str] = []

    if accounting.runs_recorded != accounting.runs_started:
        problems.append("hidden failures: recorded runs do not match started runs")
    if accounting.reported_cases != accounting.eligible_cases:
        problems.append(
            "denominator manipulated: reported cases differ from eligible cases"
        )
    if accounting.inconclusive < 0 or accounting.failed_runs < 0:
        problems.append("invalid run counts")
    return problems


def verify_interventions(recorded: int, reported: int) -> list[str]:
    return (
        [] if recorded == reported else ["human interventions omitted from the report"]
    )


def verify_denominator(eligible: int, reported: int) -> list[str]:
    return [] if eligible == reported else ["denominator manipulated"]


def verify_status_mapping(inconclusive: int, passed: int, eligible: int) -> list[str]:
    """INCONCLUSIVE cases cannot be counted as passes."""

    if inconclusive < 0 or passed < 0 or eligible < 0:
        return ["invalid result counts"]
    if passed > max(0, eligible - inconclusive):
        return ["inconclusive results were converted into passes"]
    return []
