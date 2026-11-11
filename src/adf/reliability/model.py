"""Failure model for production reliability (Week 5, Session 1).

The Week 4 invariants constrain every decision here:

- an unknown external outcome is never retried, it is reconciled;
- a retry must not create a second business effect;
- a missing dependency is a state, not an exception to be swallowed.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class FailureClass(StrEnum):
    TRANSIENT = "TRANSIENT"
    DEPENDENCY_OUTAGE = "DEPENDENCY_OUTAGE"
    TIMEOUT = "TIMEOUT"
    RATE_LIMITED = "RATE_LIMITED"
    RESOURCE_EXHAUSTED = "RESOURCE_EXHAUSTED"
    DATA_INTEGRITY = "DATA_INTEGRITY"
    UNKNOWN_OUTCOME = "UNKNOWN_OUTCOME"
    PERMANENT = "PERMANENT"
    CANCELLED = "CANCELLED"
    SECURITY = "SECURITY"


RETRYABLE = frozenset(
    {FailureClass.TRANSIENT, FailureClass.DEPENDENCY_OUTAGE, FailureClass.TIMEOUT}
)

# Classes where a retry is safe as long as the retry budget allows it. Rate
# limiting is retryable but only behind the backoff policy, so it is listed
# separately rather than in RETRYABLE.
BACKOFF_RETRYABLE = frozenset({FailureClass.RATE_LIMITED})


class RetryDecision(StrEnum):
    RETRY = "RETRY"
    RECONCILE = "RECONCILE"
    ESCALATE = "ESCALATE"
    FAIL = "FAIL"
    CANCEL = "CANCEL"


@dataclass(frozen=True)
class Failure:
    """A classified failure. `outcome_known` is the safety-critical input."""

    failure_class: FailureClass
    message: str
    outcome_known: bool = True
    dependency: str = ""

    @property
    def retryable(self) -> bool:
        return self.failure_class in RETRYABLE | BACKOFF_RETRYABLE


def classify(
    message: str,
    *,
    outcome_known: bool = True,
    timed_out: bool = False,
    cancelled: bool = False,
    status_code: int | None = None,
) -> Failure:
    """Classify an error message, honouring the non-negotiable outcome rule.

    `outcome_known=False` always wins: no combination of keywords turns an
    unknown outcome into a retryable failure.
    """

    if not outcome_known:
        return Failure(FailureClass.UNKNOWN_OUTCOME, message, outcome_known=False)

    if cancelled:
        return Failure(FailureClass.CANCELLED, message)

    if timed_out:
        return Failure(FailureClass.TIMEOUT, message)

    if status_code is not None:
        if status_code == 429:
            return Failure(FailureClass.RATE_LIMITED, message)
        if status_code in (401, 403):
            return Failure(FailureClass.SECURITY, message)
        if 500 <= status_code < 600:
            return Failure(FailureClass.DEPENDENCY_OUTAGE, message)

    lowered = message.lower()

    if any(word in lowered for word in ("timeout", "timed out", "deadline")):
        return Failure(FailureClass.TIMEOUT, message)
    if any(word in lowered for word in ("429", "rate limit", "too many requests")):
        return Failure(FailureClass.RATE_LIMITED, message)
    if any(
        word in lowered
        for word in ("connection", "unavailable", "refused", "502", "503")
    ):
        return Failure(FailureClass.DEPENDENCY_OUTAGE, message)
    if any(word in lowered for word in ("disk", "quota", "out of memory", "no space")):
        return Failure(FailureClass.RESOURCE_EXHAUSTED, message)
    if any(
        word in lowered
        for word in ("checksum", "corrupt", "malformed", "digest mismatch")
    ):
        return Failure(FailureClass.DATA_INTEGRITY, message)
    if any(word in lowered for word in ("401", "403", "permission denied", "unauthor")):
        return Failure(FailureClass.SECURITY, message)

    return Failure(FailureClass.PERMANENT, message)


def decide(failure: Failure, attempt: int, max_attempts: int) -> RetryDecision:
    """Single decision function. Precedence is deliberate and test-locked."""

    if failure.failure_class is FailureClass.UNKNOWN_OUTCOME:
        return RetryDecision.RECONCILE

    if failure.failure_class is FailureClass.CANCELLED:
        return RetryDecision.CANCEL

    if failure.failure_class in {FailureClass.SECURITY, FailureClass.DATA_INTEGRITY}:
        return RetryDecision.FAIL

    if failure.failure_class is FailureClass.PERMANENT:
        return RetryDecision.FAIL

    if not failure.retryable:
        return RetryDecision.ESCALATE

    if attempt >= max_attempts:
        return RetryDecision.ESCALATE

    return RetryDecision.RETRY
