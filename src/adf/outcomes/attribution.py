"""Outcome attribution with explicit claim levels (W9-D5).

A before/after change is association, not causation. Difference-in-differences
can support a causal claim only when its assumptions are stated and the
parallel-trends check passes; otherwise the claim is downgraded.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ClaimLevel(StrEnum):
    ASSOCIATION = "ASSOCIATION"
    CAUSAL = "CAUSAL"


@dataclass(frozen=True)
class AttributionResult:
    method: str
    effect: float
    claim_level: ClaimLevel
    assumptions: tuple[str, ...]
    acceptable: bool
    reasons: tuple[str, ...] = ()


def before_after(before: float, after: float) -> AttributionResult:
    return AttributionResult(
        method="before_after",
        effect=after - before,
        claim_level=ClaimLevel.ASSOCIATION,
        assumptions=("no concurrent interventions", "stable population"),
        acceptable=True,
        reasons=("before/after alone does not identify a causal effect",),
    )


def parallel_trends(
    treatment: list[float],
    control: list[float],
    *,
    tolerance: float = 0.1,
) -> bool:
    if len(treatment) < 2 or len(control) < 2:
        raise ValueError("parallel trends needs at least two periods per group")
    treatment_slope = treatment[-1] - treatment[0]
    control_slope = control[-1] - control[0]
    scale = max(1.0, abs(control_slope))
    return abs(treatment_slope - control_slope) / scale <= tolerance


def difference_in_differences(
    treatment_before: float,
    treatment_after: float,
    control_before: float,
    control_after: float,
    *,
    treatment_series: list[float] | None = None,
    control_series: list[float] | None = None,
) -> AttributionResult:
    if (
        control_before == control_after == 0
        and treatment_before == treatment_after == 0
    ):
        raise ValueError("no observations supplied")
    effect = (treatment_after - treatment_before) - (control_after - control_before)
    assumptions = (
        "parallel trends",
        "no spillover between groups",
        "stable composition",
        "control group unaffected by the intervention",
    )
    reasons: list[str] = []
    acceptable = True
    if treatment_series is not None and control_series is not None:
        if not parallel_trends(treatment_series, control_series):
            acceptable = False
            reasons.append("parallel trends check failed")
    else:
        reasons.append("parallel trends not tested; causal claim is conditional")
    return AttributionResult(
        method="difference_in_differences",
        effect=effect,
        claim_level=ClaimLevel.CAUSAL if acceptable else ClaimLevel.ASSOCIATION,
        assumptions=assumptions,
        acceptable=acceptable,
        reasons=tuple(reasons),
    )
