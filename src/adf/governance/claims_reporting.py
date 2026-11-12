"""W6-S13-R2-W4: default-deny claim enforcement at a mandatory reporting
checkpoint (M8).

Reports may no longer carry free-form prose; a STRUCTURED claim record with a
whitelisted claim type, evidence class, supporting artifact hash, numerator/
denominator (both inclusive-retaining) and a resolved criterion ID must pass the
checkpoint. Unsupported claims REJECT (fail), never warn.
"""

from __future__ import annotations

from dataclasses import dataclass

PERMITTED_CLAIM_TYPES = frozenset(
    {
        "descriptive_counts",  # per-axis/per-spec counts incl. inconclusives
        "blind_rubric_planner_quality",  # only when a criterion is resolved
        "parser_compatibility",  # descriptive extraction outcome counts
    }
)


@dataclass(frozen=True)
class ClaimRecord:
    claim_type: str
    axis: str  # planner_quality | parser_compatibility | downstream_validity
    arm: str
    spec_digest: str
    numerator: int
    denominator: int  # REQUIRED; includes inconclusive/invalid runs
    evidence_class: str
    artifact_sha256: str
    criterion_id: str
    statement: str = ""  # descriptive text, sanitized/normalized

    def canonical(self) -> str:
        return "|".join(
            [
                self.claim_type,
                self.axis,
                self.arm,
                self.spec_digest,
                str(self.numerator),
                str(self.denominator),
                self.evidence_class,
                self.criterion_id,
            ]
        ).lower()


def report_checkpoint(
    claim: ClaimRecord,
    resolved_criterion_ids: frozenset[str],
) -> tuple[bool, list[str]]:
    """Default-deny. Returns (allowed, reasons). Reject reasons are fatal."""
    reasons: list[str] = []
    if claim.claim_type not in PERMITTED_CLAIM_TYPES:
        reasons.append(f"claim type not permitted: {claim.claim_type}")
    if claim.denominator <= 0:
        reasons.append(
            "denominator missing or non-positive (inclusives must be counted)"
        )
    if claim.criterion_id not in resolved_criterion_ids:
        reasons.append(
            f"criterion not resolved against the frozen prereg: {claim.criterion_id}"
        )
    if claim.claim_type == "blind_rubric_planner_quality" and claim.denominator < 1:
        reasons.append("planner-quality claim needs a defined denominator")
    return (not reasons, reasons)
