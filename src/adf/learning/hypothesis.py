"""Falsifiable improvement hypothesis and versioned candidate (W6-S6)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, replace
from enum import StrEnum

PROTECTED_CONTROLS = (
    "security policy",
    "authorization rule",
    "release gate",
    "verification acceptance",
    "budget ceiling",
    "tenant isolation",
    "audit configuration",
    "evaluator permission",
)


class ProtectedControlModification(PermissionError):
    pass


class CandidateType(StrEnum):
    PROMPT = "PROMPT"
    SKILL = "SKILL"
    PLAN = "PLAN"
    STRATEGY = "STRATEGY"
    MODEL_CONFIGURATION = "MODEL_CONFIGURATION"
    MEMORY_RETRIEVAL_CONFIGURATION = "MEMORY_RETRIEVAL_CONFIGURATION"
    TOOL_ROUTING_CONFIGURATION = "TOOL_ROUTING_CONFIGURATION"
    EXECUTION_HARNESS_CONFIGURATION = "EXECUTION_HARNESS_CONFIGURATION"


@dataclass(frozen=True)
class Hypothesis:
    hypothesis_id: str
    title: str
    observed_problem: str
    supporting_evidence_refs: tuple[str, ...]
    baseline_metric: str
    proposed_change: str
    expected_metric: str
    expected_direction: str
    minimum_effect_size: float
    maximum_allowed_cost_increase: float
    critical_security_constraints: tuple[str, ...]
    evaluation_dataset_version: str
    evaluator_version: str
    experiment_design: str
    falsification_conditions: tuple[str, ...]
    created_at: str
    created_by: str
    hypothesis_version: int = 1

    def __post_init__(self) -> None:
        required = [
            self.hypothesis_id,
            self.observed_problem,
            self.baseline_metric,
            self.proposed_change,
            self.expected_metric,
            self.evaluation_dataset_version,
            self.evaluator_version,
            self.experiment_design,
            self.created_by,
        ]
        if not all(required):
            raise ValueError("hypothesis is missing a required field.")
        if not self.supporting_evidence_refs:
            raise ValueError("hypothesis requires supporting evidence references.")
        if not self.falsification_conditions:
            raise ValueError("hypothesis must state falsification conditions.")
        if not 0 < self.minimum_effect_size:
            raise ValueError("minimum_effect_size must be positive.")
        if self.maximum_allowed_cost_increase < 0:
            raise ValueError("maximum_allowed_cost_increase must be non-negative.")
        if self.expected_direction not in {"increase", "decrease"}:
            raise ValueError("expected_direction must be increase or decrease.")

    def revise(self, **changes) -> Hypothesis:
        """Any threshold change is a new hypothesis version, never an edit."""

        if "hypothesis_version" not in changes:
            changes["hypothesis_version"] = self.hypothesis_version + 1
        return replace(self, **changes)


def _digest(payload: dict) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


@dataclass(frozen=True)
class ImprovementCandidate:
    candidate_id: str
    hypothesis_id: str
    candidate_type: CandidateType
    candidate_version: int
    baseline_version: str
    change_summary: str
    changed_artifact_refs: tuple[str, ...]
    created_at: str
    creator: str
    declared_risk: str
    permitted_experiment_scope: tuple[str, ...]
    prohibited_capabilities: tuple[str, ...]
    payload: dict | None = None

    def __post_init__(self) -> None:
        if not self.candidate_id or not self.hypothesis_id or not self.creator:
            raise ValueError("candidate requires id, hypothesis and creator.")
        if not self.changed_artifact_refs:
            raise ValueError("candidate must name the artifacts it changes.")
        combined = " ".join(self.changed_artifact_refs) + " " + self.change_summary
        lowered = combined.lower().replace("_", " ").replace("-", " ")
        for control in PROTECTED_CONTROLS:
            if control in lowered:
                raise ProtectedControlModification(
                    f"candidate attempts to modify a protected control: {control}"
                )

    @property
    def digest(self) -> str:
        return _digest(
            {
                "candidate_id": self.candidate_id,
                "hypothesis_id": self.hypothesis_id,
                "type": self.candidate_type.value,
                "version": self.candidate_version,
                "baseline_version": self.baseline_version,
                "summary": self.change_summary,
                "refs": list(self.changed_artifact_refs),
                "payload": self.payload or {},
            }
        )

    def is_current(self, digest: str) -> bool:
        return self.digest == digest


@dataclass(frozen=True)
class BenchmarkManifest:
    benchmark_id: str
    dataset_version: str
    dataset_digest: str
    criteria_digest: str
    evaluator_id: str
    evaluator_version: str
    case_count: int

    def __post_init__(self) -> None:
        if self.case_count < 1:
            raise ValueError("benchmark must contain at least one case.")
        if not self.dataset_digest or not self.criteria_digest:
            raise ValueError("benchmark requires dataset and criteria digests.")
