"""Evaluation contract (minimum substrate required by Session 6).

Week 6 Days 1-5 were never implemented in this repository. This module is the
smallest honest interface Session 6 can stand on: a frozen result model that
separates observed evidence from evaluator judgment and never fills a missing
measurement with a default.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

SCHEMA_VERSION = "1.0"
EVALUATOR_VERSION = "adf-eval-0.1.0"


class EvaluationStatus(StrEnum):
    PASSED = "PASSED"
    FAILED = "FAILED"
    PARTIAL = "PARTIAL"
    INCONCLUSIVE = "INCONCLUSIVE"


@dataclass(frozen=True)
class HardGate:
    name: str
    passed: bool
    evidence_ref: str = ""

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("hard gate requires a name.")


@dataclass(frozen=True)
class QualityMetrics:
    tasks_total: int
    tasks_verified: int
    acceptance_rate: float | None
    verification_rate: float | None
    evidence_completeness: float | None
    human_interventions: int = 0
    retries: int = 0

    def __post_init__(self) -> None:
        if self.tasks_total < 0 or self.tasks_verified < 0:
            raise ValueError("task counts must be non-negative.")
        if self.tasks_verified > self.tasks_total:
            raise ValueError("verified tasks cannot exceed total tasks.")


@dataclass(frozen=True)
class CostMetrics:
    """`None` means the measurement was absent. It never means zero."""

    estimated_usd: float | None = None
    tokens: int | None = None
    duration_s: float | None = None
    cost_per_accepted_task: float | None = None

    @property
    def measured(self) -> bool:
        return self.estimated_usd is not None


@dataclass(frozen=True)
class EvaluationResult:
    evaluation_id: str
    run_id: str
    workflow_id: str
    status: EvaluationStatus
    quality: QualityMetrics
    cost: CostMetrics
    failure_classes: tuple[str, ...]
    hard_gates: tuple[HardGate, ...]
    blockers: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()
    evaluator_version: str = EVALUATOR_VERSION
    evidence_schema_version: str = SCHEMA_VERSION
    dataset_id: str = ""
    dataset_version: str = ""
    contract_id: str = ""
    evidence_digest: str = ""
    evaluated_at: str = ""
    facts: dict[str, Any] = field(default_factory=dict)

    @property
    def hard_gate_failed(self) -> bool:
        return any(not gate.passed for gate in self.hard_gates)

    def as_dict(self) -> dict:
        return {
            "evaluation_id": self.evaluation_id,
            "run_id": self.run_id,
            "workflow_id": self.workflow_id,
            "status": self.status.value,
            "quality": {
                "tasks_total": self.quality.tasks_total,
                "tasks_verified": self.quality.tasks_verified,
                "acceptance_rate": self.quality.acceptance_rate,
                "verification_rate": self.quality.verification_rate,
                "evidence_completeness": self.quality.evidence_completeness,
                "human_interventions": self.quality.human_interventions,
                "retries": self.quality.retries,
            },
            "cost": {
                "estimated_usd": self.cost.estimated_usd,
                "tokens": self.cost.tokens,
                "duration_s": self.cost.duration_s,
                "cost_per_accepted_task": self.cost.cost_per_accepted_task,
                "measured": self.cost.measured,
            },
            "failure_classes": list(self.failure_classes),
            "hard_gates": [
                {"name": g.name, "passed": g.passed, "evidence_ref": g.evidence_ref}
                for g in self.hard_gates
            ],
            "blockers": list(self.blockers),
            "limitations": list(self.limitations),
            "evaluator_version": self.evaluator_version,
            "evidence_schema_version": self.evidence_schema_version,
            "dataset_id": self.dataset_id,
            "dataset_version": self.dataset_version,
            "contract_id": self.contract_id,
            "evidence_digest": self.evidence_digest,
            "evaluated_at": self.evaluated_at,
            "facts": self.facts,
        }
