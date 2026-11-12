"""W6-S13-R1 Workstream 1: output classification from observable raw evidence.

Taxonomy (as authorised): REFUSAL, TRUNCATED, EMPTY_OUTPUT, EXTRACTION_FAILURE,
INVALID_PLAN, VALID_PLAN, PROVIDER_ERROR, INCONCLUSIVE.

Principles:
- Classification is based on observable raw evidence (bytes present, content
  markers, parser extraction and validation results, provider error signals).
- Duration and cost are NEVER inputs to classification ("not latency thresholds
  alone"). The legacy S12 INCONCLUSIVE runs therefore must stay INCONCLUSIVE until
  their raw bytes are examined - they cannot be reclassified from the ledger.
- Missing raw bytes -> INCONCLUSIVE, never inferred success or failure.
"""

from __future__ import annotations

REFUSAL = "REFUSAL"
TRUNCATED = "TRUNCATED"
EMPTY_OUTPUT = "EMPTY_OUTPUT"
EXTRACTION_FAILURE = "EXTRACTION_FAILURE"
INVALID_PLAN = "INVALID_PLAN"
VALID_PLAN = "VALID_PLAN"
PROVIDER_ERROR = "PROVIDER_ERROR"
INCONCLUSIVE = "INCONCLUSIVE"

TERMINAL = frozenset(
    {
        REFUSAL,
        TRUNCATED,
        EMPTY_OUTPUT,
        EXTRACTION_FAILURE,
        INVALID_PLAN,
        VALID_PLAN,
        PROVIDER_ERROR,
        INCONCLUSIVE,
    }
)

_REFUSAL_TOKENS = (
    "cannot",
    "can't",
    "unable",
    "refus",
    "not able to",
    "won't complete",
    "cannot help",
)
_TRUNCATION_TOKENS = ("assistant:", "tool_use", "finish_reason", "<|endoftext|>")


def classify_raw(
    raw_bytes: bytes | None,
    *,
    extracted: bool = False,
    validated: bool = False,
    provider_error: bool = False,
    complete_output_expected: bool = True,
) -> tuple[str, str]:
    """Return (outcome, basis). `latency`/`cost` are intentionally NOT parameters."""
    if provider_error:
        return (PROVIDER_ERROR, "explicit provider/transport error signal from caller")
    if raw_bytes is None:
        return (INCONCLUSIVE, "raw bytes absent; cannot classify from raw evidence")
    text = raw_bytes.decode("utf-8", errors="replace")
    if text.strip() == "":
        return (EMPTY_OUTPUT, "empty output bytes")

    if not extracted:
        low = text.lower()
        if not complete_output_expected:
            return (
                INCONCLUSIVE,
                "output incomplete by contract; evidence insufficient",
            )
        if any(tok in low for tok in _REFUSAL_TOKENS):
            return (REFUSAL, "refusal marker present in raw output")
        if any(tok in low for tok in _TRUNCATION_TOKENS):
            return (TRUNCATED, "truncation marker present in raw output")
        shortened = len(text) < 400 and "# TASK" in text
        # NOTE: a short/cheap run is NOT used here as evidence; only byte length
        # heuristics with explicit basis. Duration is never consulted.
        base = "complete-looking output but parser returned no extracted plan"
        if shortened:
            return (INCONCLUSIVE, base + "; output too short to be a complete plan")
        return (EXTRACTION_FAILURE, base)
    return (
        VALID_PLAN if validated else INVALID_PLAN,
        "extracted plan; validation result",
    )


def is_terminal(tag: str) -> bool:
    return tag in TERMINAL
