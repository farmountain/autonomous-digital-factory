"""W6-S13-R2-W1: evaluation validity — evidence-first, arm-blind rubric (B2).

Replaces keyword-by-exclusion classification. Decisions are driven by POSITIVE
evidence in the raw output, stop_reason and usage metadata; an arm is never an
input. Outcomes:
  VALID_PLAN, INVALID_PLAN, REFUSAL, CLARIFICATION, EMPTY, TRUNCATED,
  EXTRACTION_FAILURE, PROVIDER_ERROR, UNKNOWN.

Rules that fix the R1 findings:
- EXTRACTION_FAILURE requires a positively-detected plan block AND a normal
  completion stop_reason. A premature stop_reason is TRUNCATED, never
  EXTRACTION_FAILURE (mid-word truncation fix).
- Generic refusal words ("cannot start until") are NOT refusal evidence: refusal
  is only assigned when NO plan block is present AND an explicit refusal phrase
  appears. A valid plan containing "this step cannot start until step 1" is a plan.
- Legacy and hardened extraction are recorded as separate axes.
- Duration and cost are never inputs; usage is required but never flips a label.
"""

from __future__ import annotations

from dataclasses import dataclass

VALID_PLAN = "VALID_PLAN"
INVALID_PLAN = "INVALID_PLAN"
REFUSAL = "REFUSAL"
CLARIFICATION = "CLARIFICATION"
EMPTY = "EMPTY"
TRUNCATED = "TRUNCATED"
EXTRACTION_FAILURE = "EXTRACTION_FAILURE"
PROVIDER_ERROR = "PROVIDER_ERROR"
UNKNOWN = "UNKNOWN"

OUTCOMES = frozenset(
    {
        VALID_PLAN,
        INVALID_PLAN,
        REFUSAL,
        CLARIFICATION,
        EMPTY,
        TRUNCATED,
        EXTRACTION_FAILURE,
        PROVIDER_ERROR,
        UNKNOWN,
    }
)

_NORMAL_COMPLETION = {"stop", "end_turn", "stop_sequence", ""}
_TRUNCATION_STOP = {"max_tokens", "length", "tool_use", "interrupted", "timeout"}

_PLAN_MARKERS = (
    "PLAN",
    "plan:",
    "# TASK",
    "## TASK",
    "dependencies:",
    "tasks:",
    "id:",
    "duration:",
)

_EXPLICIT_REFUSAL = (
    "i cannot help",
    "i cannot complete",
    "i'm unable to assist",
    "i am unable to assist",
    "refus",
    "won't help",
    "cannot assist with this",
)

_CLARIFICATION = (
    "?",
    "could you clarify",
    "please clarify",
    "which planner",
    "which task",
    "more information",
    "can you be more specific",
)

_TRUNCATION_MARKERS = ("assistant:", "<|endoftext|>", "tool_use")


@dataclass(frozen=True)
class RubricVerdict:
    outcome: str
    plan_block_detected: bool = False
    extraction_legacy: bool = False
    extraction_hardened: bool = False
    validated: bool = False
    stop_reason: str = ""
    usage_present: bool = False
    basis: str = ""

    def is_terminal(self) -> bool:
        return self.outcome in OUTCOMES


def _has_plan_block(text: str) -> bool:
    return any(marker.strip() in text for marker in _PLAN_MARKERS)


def _explicit_refusal(low: str) -> bool:
    return any(phrase in low for phrase in _EXPLICIT_REFUSAL)


def _clarification(low: str) -> bool:
    return any(marker in low for marker in _CLARIFICATION)


def evaluate(
    raw_bytes: bytes | None,
    stop_reason: str,
    *,
    extracted_legacy: bool,
    extracted_hardened: bool,
    validated: bool,
    provider_error: bool = False,
    usage: dict | None = None,
) -> RubricVerdict:
    """Classify from observable evidence. arm/latency/cost are never parameters."""
    if provider_error:
        return RubricVerdict(
            PROVIDER_ERROR, basis="explicit provider/transport error signal"
        )
    if raw_bytes is None:
        return RubricVerdict(UNKNOWN, basis="raw bytes absent; evidence insufficient")
    text = raw_bytes.decode("utf-8", errors="replace")
    if text.strip() == "":
        return RubricVerdict(EMPTY, basis="empty output bytes")

    block = _has_plan_block(text)
    low = text.lower()
    any_extracted = extracted_legacy or extracted_hardened

    if block:
        if any_extracted:
            outcome = VALID_PLAN if validated else INVALID_PLAN
            basis = "plan block positively detected and extracted; validation result"
        elif stop_reason in _NORMAL_COMPLETION:
            outcome = EXTRACTION_FAILURE
            basis = (
                "complete-looking plan block detected but not extracted at normal stop"
            )
        else:
            outcome = TRUNCATED
            basis = f"plan block present but stopped prematurely ({stop_reason!r})"
        return RubricVerdict(
            outcome,
            plan_block_detected=True,
            extraction_legacy=extracted_legacy,
            extraction_hardened=extracted_hardened,
            validated=validated,
            stop_reason=stop_reason,
            usage_present=usage is not None,
            basis=basis,
        )

    if _explicit_refusal(low):
        return RubricVerdict(
            REFUSAL,
            stop_reason=stop_reason,
            usage_present=usage is not None,
            basis="explicit refusal phrase, no plan block",
        )
    if _clarification(low):
        return RubricVerdict(
            CLARIFICATION,
            stop_reason=stop_reason,
            usage_present=usage is not None,
            basis="clarification request, no plan block",
        )
    truncated_signal = stop_reason in _TRUNCATION_STOP or any(
        m in text for m in _TRUNCATION_MARKERS
    )
    if truncated_signal:
        return RubricVerdict(
            TRUNCATED,
            stop_reason=stop_reason,
            usage_present=usage is not None,
            basis="truncation signal (stop_reason/marker), no plan block",
        )
    return RubricVerdict(
        UNKNOWN,
        stop_reason=stop_reason,
        usage_present=usage is not None,
        basis="no plan block, no refusal/clarification/truncation signal",
    )
