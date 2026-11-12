"""W6-S13 pre-execution prerequisite: separate planner quality from parser
compatibility.

A raw planner output and the normalized plan extracted from it are assessed on
independent axes. A run where raw quality is high but extraction failed is a
parser-compatibility finding, NOT a planning failure - and must be labelled
accordingly rather than collapsing into a single acceptance value.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class RawAssessment:
    """Assessment of the raw planner output before any extraction."""

    produced_text: bool
    text_length: int
    contains_plan_marker: bool
    reason: str = ""


@dataclass(frozen=True)
class NormalizedAssessment:
    """Assessment of the plan after extraction + validation."""

    extracted: bool
    valid_dag: bool
    passes_criteria: bool
    issue_codes: tuple[str, ...] = field(default_factory=tuple)

    def is_valid_plan(self) -> bool:
        return self.extracted and self.valid_dag and self.passes_criteria

    def classification(self) -> str:
        """Independent axis classification; never conflates parsing with planning."""
        if not self.extracted:
            return "EXTRACTION_FAILED"
        if not self.valid_dag:
            return "DAG_INVALID"
        if not self.passes_criteria:
            return "CRITERIA_FAILED"
        return "VALID_PLAN"


def classify(raw: RawAssessment, normalized: NormalizedAssessment) -> str:
    """Give a single honest label, keeping the two axes visible in the reason."""
    if raw.produced_text and not normalized.extracted:
        return (
            f"INCONCLUSIVE_BY_EXTRACTION: raw output present "
            f"({raw.text_length} chars) but no plan extracted; "
            "not a demonstrated planning failure"
        )
    return f"{normalized.classification()}: {raw.reason}".strip(": ")
