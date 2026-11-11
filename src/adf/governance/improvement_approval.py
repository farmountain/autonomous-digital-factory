"""Approval contract for improvement candidates (W6-S6).

Approval is provenance-bound: it names the exact candidate digest, experiment,
evaluation, baseline, benchmark and evaluator versions. Mutating the candidate
invalidates the approval. A test fixture is never represented as a human decision.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ApprovalDecision(StrEnum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    HELD = "HELD"


class ReviewerAuthority(StrEnum):
    HUMAN = "HUMAN"
    POLICY_SERVICE = "POLICY_SERVICE"


@dataclass(frozen=True)
class ApprovalRecord:
    approval_id: str
    candidate_id: str
    candidate_digest: str
    experiment_id: str
    evaluation_id: str
    baseline_digest: str
    benchmark_version: str
    evaluator_version: str
    decision: ApprovalDecision
    reviewer_identity: str
    reviewer_authority: ReviewerAuthority
    rationale: str
    approved_scope: tuple[str, ...]
    prohibited_scope: tuple[str, ...]
    timestamp: str

    def __post_init__(self) -> None:
        required = [
            self.approval_id,
            self.candidate_id,
            self.candidate_digest,
            self.experiment_id,
            self.evaluation_id,
            self.baseline_digest,
            self.benchmark_version,
            self.evaluator_version,
            self.reviewer_identity,
            self.rationale,
        ]
        if not all(required):
            raise ValueError("approval record is missing a required field.")
        if not self.approved_scope:
            raise ValueError("approval must state what it authorizes.")
        if not self.prohibited_scope:
            raise ValueError("approval must state what it does not authorize.")

    def binds(
        self, candidate, experiment, benchmark_version: str, evaluator_version: str
    ) -> list[str]:
        problems = []
        if not candidate.is_current(self.candidate_digest):
            problems.append("candidate changed after approval")
        if candidate.candidate_id != self.candidate_id:
            problems.append("approval names a different candidate")
        if experiment.spec.experiment_id != self.experiment_id:
            problems.append("approval names a different experiment")
        if benchmark_version != self.benchmark_version:
            problems.append("benchmark version mismatch")
        if evaluator_version != self.evaluator_version:
            problems.append("evaluator version mismatch")
        return problems


def is_self_approval(approval: ApprovalRecord, creator: str) -> bool:
    return approval.reviewer_identity == creator
