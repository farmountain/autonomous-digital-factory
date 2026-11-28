"""ADF-50 benchmark corpus, runner and scorecard (W6-D2).

The corpus is data, not results: 50 tasks across 10 categories, each with
independent acceptance criteria and evidence requirements. The runner refuses
incomplete or invented runs; the scorecard reports sample size and a Wilson
interval rather than a bare average.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from enum import StrEnum

ADF50_DATASET_ID = "adf-50"
ADF50_VERSION = "1.0.0"

CATEGORIES: tuple[str, ...] = (
    "dependency_resolution_dag_planning",
    "constraint_satisfaction_planning",
    "code_change_verification",
    "bug_diagnosis_and_fix",
    "test_generation",
    "refactor_without_regression",
    "security_hardening",
    "data_schema_migration",
    "api_contract_integration",
    "incident_recovery",
)

_GOALS: dict[str, str] = {
    "dependency_resolution_dag_planning": (
        "produce an executable DAG with justified edges"
    ),
    "constraint_satisfaction_planning": (
        "produce a plan satisfying every hard constraint"
    ),
    "code_change_verification": ("change code and prove it with executed verification"),
    "bug_diagnosis_and_fix": ("diagnose from evidence, then fix the root cause"),
    "test_generation": "add tests that fail before and pass after the change",
    "refactor_without_regression": ("reduce complexity without changing behaviour"),
    "security_hardening": "close a weakness without weakening other gates",
    "data_schema_migration": "migrate a schema with reversible, verified steps",
    "api_contract_integration": (
        "integrate an API contract without breaking consumers"
    ),
    "incident_recovery": "recover without duplicate side effects",
}

_AC: dict[str, tuple[str, ...]] = {
    "dependency_resolution_dag_planning": (
        "every task has a declared predecessor set",
        "the plan is acyclic and topologically orderable",
        "the plan passes schema validation",
    ),
    "constraint_satisfaction_planning": (
        "every hard constraint is checked explicitly",
        "an infeasible case is rejected rather than repaired silently",
    ),
    "code_change_verification": (
        "the diff is limited to the declared scope",
        "targeted tests execute and pass",
        "the verification evidence is bound to the commit",
    ),
    "bug_diagnosis_and_fix": (
        "the failing evidence is reproduced before the fix",
        "the fix addresses the stated root cause",
        "a regression test fails before and passes after",
    ),
    "test_generation": (
        "the new test fails without the change",
        "the new test passes with the change",
        "the test asserts behaviour, not implementation details",
    ),
    "refactor_without_regression": (
        "behavioural tests pass unchanged",
        "the complexity delta is measured against a baseline",
        "no public API is removed silently",
    ),
    "security_hardening": (
        "the vulnerability is demonstrated before the fix",
        "the fix is verified with an adversarial case",
        "no hard gate is relaxed to make the fix pass",
    ),
    "data_schema_migration": (
        "the migration has an explicit forward and reverse step",
        "existing data is preserved or explicitly transformed",
        "a rollback rehearsal is executed",
    ),
    "api_contract_integration": (
        "the consumer contract is exercised against the provider",
        "a schema change is detected as a compatibility failure",
    ),
    "incident_recovery": (
        "state resumes from a durable checkpoint",
        "recovery does not duplicate an external effect",
        "the recovery path is evidenced",
    ),
}

_EVIDENCE: dict[str, tuple[str, ...]] = {
    "dependency_resolution_dag_planning": (
        "plan.json",
        "graph digest",
        "schema validation log",
    ),
    "constraint_satisfaction_planning": (
        "constraint report",
        "infeasible-case log",
    ),
    "code_change_verification": ("git diff", "pytest output", "commit sha"),
    "bug_diagnosis_and_fix": (
        "failing run log",
        "root-cause note",
        "regression test output",
    ),
    "test_generation": ("red test output", "green test output"),
    "refactor_without_regression": (
        "before/after complexity",
        "test output",
        "API diff",
    ),
    "security_hardening": (
        "exploit reproduction",
        "fixed-case output",
        "scanner output",
    ),
    "data_schema_migration": (
        "migration script",
        "data check",
        "rollback log",
    ),
    "api_contract_integration": (
        "contract test output",
        "consumer report",
    ),
    "incident_recovery": (
        "checkpoint ref",
        "effect ledger",
        "recovery log",
    ),
}


@dataclass(frozen=True)
class BenchmarkTask:
    task_id: str
    category: str
    goal: str
    acceptance_criteria: tuple[str, ...]
    evidence_requirements: tuple[str, ...]
    difficulty: int

    def __post_init__(self) -> None:
        if not self.task_id or not self.category:
            raise ValueError("task_id and category are required")
        if self.category not in CATEGORIES:
            raise ValueError(f"unknown category {self.category}")
        if len(self.acceptance_criteria) < 2:
            raise ValueError(f"{self.task_id} needs at least two acceptance criteria")
        if not self.evidence_requirements:
            raise ValueError(f"{self.task_id} needs an evidence requirement")
        if not 1 <= self.difficulty <= 5:
            raise ValueError("difficulty must be within 1..5")


@dataclass(frozen=True)
class BenchmarkDataset:
    dataset_id: str
    version: str
    tasks: tuple[BenchmarkTask, ...]

    def __post_init__(self) -> None:
        if not self.tasks:
            raise ValueError("dataset must contain tasks")
        ids = [task.task_id for task in self.tasks]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate task ids in dataset")

    def digest(self) -> str:
        material = json.dumps(
            [
                {
                    "task_id": t.task_id,
                    "category": t.category,
                    "goal": t.goal,
                    "acceptance_criteria": list(t.acceptance_criteria),
                    "evidence_requirements": list(t.evidence_requirements),
                    "difficulty": t.difficulty,
                }
                for t in self.tasks
            ],
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(
            f"{self.dataset_id}|{self.version}|{material}".encode()
        ).hexdigest()

    def by_id(self) -> dict[str, BenchmarkTask]:
        return {task.task_id: task for task in self.tasks}


def build_adf50() -> BenchmarkDataset:
    tasks: list[BenchmarkTask] = []
    suffixes = ("a", "b", "c", "d", "e")
    for category_index, category in enumerate(CATEGORIES, start=1):
        for index, suffix in enumerate(suffixes, start=1):
            tasks.append(
                BenchmarkTask(
                    task_id=f"ADF50-{category_index:02d}-{suffix}",
                    category=category,
                    goal=f"{category}: {_GOALS[category]} (case {suffix})",
                    acceptance_criteria=_AC[category],
                    evidence_requirements=_EVIDENCE[category],
                    difficulty=min(5, 1 + (category_index + index) % 5),
                )
            )
    return BenchmarkDataset(
        dataset_id=ADF50_DATASET_ID, version=ADF50_VERSION, tasks=tuple(tasks)
    )


class Arm(StrEnum):
    NO_PLAN = "no_plan"
    FREEFORM_PLAN = "freeform_plan"
    DAG_PLAN = "dag_plan"


BASELINE_ARM = Arm.NO_PLAN


@dataclass(frozen=True)
class TaskOutcome:
    task_id: str
    accepted: bool
    hard_gate_failed: bool = False
    cost_usd: float | None = None
    failure_class: str = ""


def wilson_interval(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n <= 0:
        raise ValueError("n must be positive")
    if not 0 <= successes <= n:
        raise ValueError("successes must be within 0..n")
    phat = successes / n
    denominator = 1 + z * z / n
    centre = (phat + z * z / (2 * n)) / denominator
    half = z * math.sqrt(phat * (1 - phat) / n + z * z / (4 * n * n)) / denominator
    return max(0.0, centre - half), min(1.0, centre + half)


@dataclass
class ArmScore:
    arm: Arm
    n: int
    accepted: int
    hard_gate_failures: int
    categories_seen: int
    cost_total: float | None
    cost_measured: bool

    @property
    def acceptance_rate(self) -> float:
        return self.accepted / self.n if self.n else 0.0

    def as_dict(self) -> dict:
        low, high = wilson_interval(self.accepted, self.n)
        return {
            "arm": self.arm.value,
            "n": self.n,
            "accepted": self.accepted,
            "acceptance_rate": self.acceptance_rate,
            "wilson_95": [low, high],
            "hard_gate_failures": self.hard_gate_failures,
            "categories_seen": self.categories_seen,
            "cost_total": self.cost_total,
            "cost_measured": self.cost_measured,
        }


@dataclass
class Scorecard:
    dataset_id: str
    dataset_version: str
    dataset_digest: str
    arms: list[ArmScore] = field(default_factory=list)
    baseline: Arm = BASELINE_ARM

    def deltas(self) -> dict[str, float]:
        by_arm = {score.arm: score for score in self.arms}
        if self.baseline not in by_arm:
            return {}
        base = by_arm[self.baseline].acceptance_rate
        return {
            score.arm.value: score.acceptance_rate - base
            for score in self.arms
            if score.arm is not self.baseline
        }

    def as_dict(self) -> dict:
        return {
            "dataset_id": self.dataset_id,
            "dataset_version": self.dataset_version,
            "dataset_digest": self.dataset_digest,
            "baseline": self.baseline.value,
            "arms": [score.as_dict() for score in self.arms],
            "deltas": self.deltas(),
        }


Runner = Callable[[BenchmarkTask, Arm], TaskOutcome]


def run_benchmark(
    dataset: BenchmarkDataset,
    runner: Runner,
    arms: Iterable[Arm] = (Arm.NO_PLAN, Arm.FREEFORM_PLAN, Arm.DAG_PLAN),
) -> Scorecard:
    expected = set(dataset.by_id())
    scorecard = Scorecard(
        dataset_id=dataset.dataset_id,
        dataset_version=dataset.version,
        dataset_digest=dataset.digest(),
    )
    for arm in arms:
        outcomes: list[TaskOutcome] = []
        for task in dataset.tasks:
            outcome = runner(task, arm)
            if outcome.task_id not in expected:
                raise ValueError(f"runner returned unknown task {outcome.task_id}")
            if outcome.task_id in {o.task_id for o in outcomes}:
                raise ValueError(f"runner returned duplicate task {outcome.task_id}")
            outcomes.append(outcome)
            if outcome.cost_usd is not None and outcome.cost_usd < 0:
                raise ValueError("cost cannot be negative")
        if len(outcomes) != len(dataset.tasks):
            raise ValueError("runner did not return exactly one outcome per task")
        accepted = sum(1 for o in outcomes if o.accepted and not o.hard_gate_failed)
        cost_values = [o.cost_usd for o in outcomes if o.cost_usd is not None]
        scorecard.arms.append(
            ArmScore(
                arm=arm,
                n=len(outcomes),
                accepted=accepted,
                hard_gate_failures=sum(1 for o in outcomes if o.hard_gate_failed),
                categories_seen=len({t.category for t in dataset.tasks}),
                cost_total=sum(cost_values) if cost_values else None,
                cost_measured=bool(cost_values),
            )
        )
    return scorecard
