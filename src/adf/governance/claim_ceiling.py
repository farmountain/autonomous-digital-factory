"""W6-S13-R1 Workstream 6: S13 claim ceiling (fixes M8).

The nine process gates never set an outcome threshold and never defined "success".
This module bounds what S13 may legitimately claim, regardless of the observed
results, so the experiment cannot license an unsupported improvement claim.
"""

from __future__ import annotations

REQUIREMENTS = [
    "descriptive per-axis, per-spec counts, including inconclusives",
    "explicit pre-defined blind-rubric criterion met (candidate improves planner "
    "quality only if that criterion is met)",
]

PROHIBITIONS = [
    "candidate improves planner quality",
    "cost-efficiency claim",
    "generalization beyond provenance",
    "replacement recommendation",
    "autonomous learning established",
]


def validate_claim(text: str) -> tuple[bool, list[str]]:
    """Return (allowed, reasons). A prohibited phrase -> not allowed, subject to
    the declared blind-rubric exception for the planner-quality phrase."""
    low = text.lower()
    reasons: list[str] = []
    blind_rubric_met = "blind-rubric criterion is met" in low
    for phrase in PROHIBITIONS:
        if phrase in low:
            if phrase == "candidate improves planner quality" and blind_rubric_met:
                continue  # explicit pre-defined criterion qualifies the claim
            reasons.append(f"prohibited: {phrase}")
    if reasons:
        return False, reasons
    if not any(r.lower() in low for r in REQUIREMENTS):
        reasons.append("claim not tied to a pre-defined outcome criterion")
    return True, reasons
