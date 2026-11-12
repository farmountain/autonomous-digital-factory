"""S13-R3 v3.1 Phase A: claims gate (V3-08 + V3.1-3).

A confirmatory (non-LEGACY) claim is permitted ONLY when: a provider-signed receipt
flag is present (A10 hard gate), the validity monitor does not block, the claim is
typed with a whitelisted claim_type tied to axis and a ≥1 denominator, and no
machine-readable bias residual is pending. Everything else fails closed.
"""

from __future__ import annotations

from dataclasses import dataclass

PERMITTED_TYPES = frozenset(
    {"descriptive_counts", "blind_rubric_planner_quality", "parser_compatibility"}
)


@dataclass(frozen=True)
class ClaimVerdict:
    allowed: bool
    reasons: list[str]


class ClaimsGate:
    def authorize(
        self,
        *,
        claim_type: str,
        axis: str,
        numerator: int,
        denominator: int,
        evidence_class: str,
        provider_receipt: bool,
        monitor_blocks: bool,
    ) -> ClaimVerdict:
        reasons: list[str] = []
        if claim_type not in PERMITTED_TYPES:
            reasons.append(f"claim type not permitted: {claim_type}")
        if denominator < 1:
            reasons.append("denominator must be >= 1")
        if not (0 <= numerator <= denominator):
            reasons.append("numerator must satisfy 0 <= n <= d")
        if evidence_class not in ("LEGACY", "LIVE"):
            reasons.append(f"unknown evidence class: {evidence_class}")
        if not monitor_blocks and evidence_class == "LIVE" and not provider_receipt:
            reasons.append(
                "confirmatory LIVE claim requires a provider-signed "
                "receipt (A10 hard gate)"
            )
        if monitor_blocks:
            reasons.append(
                "validity monitor blocks confirmatory claims (bias residual pending)"
            )
        return ClaimVerdict(not reasons, reasons)
