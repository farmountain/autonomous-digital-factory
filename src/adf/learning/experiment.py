"""Budget-bounded offline experiment runner (W6-S6).

Every run is recorded, including failures and aborts. The runner cannot reach
production tools and stops when a declared budget is exhausted.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum

from adf.learning.hypothesis import BenchmarkManifest

PRODUCTION_TOOLS = frozenset(
    {"deploy", "release", "production_shell", "grant_approval"}
)


class RunStatus(StrEnum):
    PASSED = "PASSED"
    FAILED = "FAILED"
    TIMEOUT = "TIMEOUT"
    ABORTED = "ABORTED"
    INCONCLUSIVE = "INCONCLUSIVE"


class ExperimentStatus(StrEnum):
    COMPLETED = "COMPLETED"
    BUDGET_EXHAUSTED = "BUDGET_EXHAUSTED"
    ABORTED = "ABORTED"


@dataclass(frozen=True)
class ExperimentBudget:
    runs: int = 10
    seconds: float = 600.0
    cost_usd: float = 1.0

    def __post_init__(self) -> None:
        if self.runs < 1 or self.seconds <= 0 or self.cost_usd <= 0:
            raise ValueError("budgets must be positive.")


@dataclass(frozen=True)
class ExperimentSpec:
    experiment_id: str
    hypothesis_id: str
    candidate_id: str
    baseline_id: str
    benchmark: BenchmarkManifest
    allowed_tools: tuple[str, ...]
    seed: int = 0
    budget: ExperimentBudget = ExperimentBudget()

    def __post_init__(self) -> None:
        bad = set(self.allowed_tools) & PRODUCTION_TOOLS
        if bad:
            raise PermissionError(
                f"experiment may not use production tools: {sorted(bad)}"
            )
        if not self.experiment_id:
            raise ValueError("experiment_id is required.")


@dataclass(frozen=True)
class RunRecord:
    case_id: str
    status: RunStatus
    cost_usd: float | None = None
    duration_s: float | None = None
    human_intervention: bool = False
    failure_class: str = ""
    output_digest: str = ""


@dataclass
class ExperimentRecord:
    spec: ExperimentSpec
    runs: list[RunRecord] = field(default_factory=list)
    status: ExperimentStatus = ExperimentStatus.COMPLETED
    spent_usd: float = 0.0
    elapsed_s: float = 0.0
    started_at: str = ""
    completed_at: str = ""

    @property
    def run_count(self) -> int:
        return len(self.runs)

    @property
    def passed(self) -> int:
        return sum(1 for run in self.runs if run.status is RunStatus.PASSED)

    def as_dict(self) -> dict:
        return {
            "experiment_id": self.spec.experiment_id,
            "hypothesis_id": self.spec.hypothesis_id,
            "candidate_id": self.spec.candidate_id,
            "baseline_id": self.spec.baseline_id,
            "benchmark_id": self.spec.benchmark.benchmark_id,
            "dataset_version": self.spec.benchmark.dataset_version,
            "evaluator_version": self.spec.benchmark.evaluator_version,
            "seed": self.spec.seed,
            "allowed_tools": list(self.spec.allowed_tools),
            "status": self.status.value,
            "runs_recorded": self.run_count,
            "runs_passed": self.passed,
            "spent_usd": self.spent_usd,
            "elapsed_s": self.elapsed_s,
            "runs": [
                {
                    "case_id": run.case_id,
                    "status": run.status.value,
                    "cost_usd": run.cost_usd,
                    "duration_s": run.duration_s,
                    "human_intervention": run.human_intervention,
                    "failure_class": run.failure_class,
                    "output_digest": run.output_digest,
                }
                for run in self.runs
            ],
        }


def run_experiment(
    spec: ExperimentSpec,
    cases: tuple[str, ...],
    execute: Callable[[str], RunRecord],
    *,
    clock: Callable[[], float] | None = None,
) -> ExperimentRecord:
    """Run up to `budget.runs` cases; every attempted run is recorded."""

    record = ExperimentRecord(spec=spec, started_at="deterministic")
    now = clock or (lambda: float(record.elapsed_s))

    for case_id in cases:
        if record.run_count >= spec.budget.runs:
            record.status = ExperimentStatus.BUDGET_EXHAUSTED
            break

        try:
            run = execute(case_id)
        except Exception as error:  # noqa: BLE001 - failures are data
            run = RunRecord(
                case_id=case_id,
                status=RunStatus.ABORTED,
                failure_class=type(error).__name__,
            )

        record.runs.append(run)
        record.elapsed_s = (
            now() if clock else record.elapsed_s + (run.duration_s or 0.0)
        )
        record.spent_usd += run.cost_usd or 0.0

        if (
            record.spent_usd > spec.budget.cost_usd
            or record.elapsed_s > spec.budget.seconds
        ):
            record.status = ExperimentStatus.BUDGET_EXHAUSTED
            break

    record.completed_at = "deterministic"
    return record
