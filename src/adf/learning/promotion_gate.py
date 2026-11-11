"""Promotion gate: approval grants a candidate, never a deployment (W6-S6)."""

from __future__ import annotations

from dataclasses import dataclass

from adf.evaluation.regression import RegressionReport
from adf.governance.improvement_approval import (
    ApprovalDecision,
    ApprovalRecord,
    is_self_approval,
)
from adf.learning.experiment import ExperimentRecord
from adf.learning.hypothesis import ImprovementCandidate


@dataclass(frozen=True)
class PromotionOutcome:
    allowed: bool
    reasons: tuple[str, ...]
    deployment_allowed: bool = False

    def as_dict(self) -> dict:
        return {
            "allowed": self.allowed,
            "reasons": list(self.reasons),
            "deployment_allowed": self.deployment_allowed,
        }


def evaluate_promotion(
    candidate: ImprovementCandidate,
    experiment: ExperimentRecord,
    regression: RegressionReport,
    approval: ApprovalRecord,
    *,
    reviewer_authority_allowed: tuple[str, ...] = ("HUMAN", "POLICY_SERVICE"),
) -> PromotionOutcome:
    reasons: list[str] = []

    reasons.extend(
        approval.binds(
            candidate,
            experiment,
            experiment.spec.benchmark.dataset_version,
            experiment.spec.benchmark.evaluator_version,
        )
    )

    if is_self_approval(approval, candidate.creator):
        reasons.append("candidate creator cannot approve its own candidate")
    if approval.reviewer_authority.value not in reviewer_authority_allowed:
        reasons.append("reviewer lacks promotion authority")
    if approval.decision is not ApprovalDecision.APPROVED:
        reasons.append(f"approval decision is {approval.decision.value}")
    if not regression.passed:
        reasons.append("regression did not pass")
        if regression.blocks:
            reasons.extend(f"regression block: {block}" for block in regression.blocks)
    if experiment.status.value != "COMPLETED":
        reasons.append(f"experiment status is {experiment.status.value}")
    if experiment.run_count == 0:
        reasons.append("experiment recorded no runs")

    return PromotionOutcome(
        allowed=not reasons, reasons=tuple(reasons), deployment_allowed=False
    )
