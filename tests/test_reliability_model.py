"""Failure classification and retry decisions (Week 5)."""

import pytest

from adf.reliability.model import (
    Failure,
    FailureClass,
    RetryDecision,
    classify,
    decide,
)


def test_unknown_outcome_always_wins():
    failure = classify(
        "timeout after commit",
        outcome_known=False,
        timed_out=True,
        cancelled=True,
        status_code=503,
    )

    assert failure.failure_class is FailureClass.UNKNOWN_OUTCOME
    assert failure.outcome_known is False
    assert failure.retryable is False


def test_unknown_outcome_is_reconciled_even_when_budget_is_exhausted():
    failure = Failure(FailureClass.UNKNOWN_OUTCOME, "lost", outcome_known=False)

    assert decide(failure, attempt=99, max_attempts=3) is RetryDecision.RECONCILE


def test_cancellation_takes_precedence_over_timeout():
    failure = classify("timeout", timed_out=True, cancelled=True)

    assert failure.failure_class is FailureClass.CANCELLED
    assert decide(failure, attempt=0, max_attempts=3) is RetryDecision.CANCEL


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (429, FailureClass.RATE_LIMITED),
        (401, FailureClass.SECURITY),
        (403, FailureClass.SECURITY),
        (503, FailureClass.DEPENDENCY_OUTAGE),
    ],
)
def test_status_codes_classify(status, expected):
    assert classify("boom", status_code=status).failure_class is expected


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("Connection refused", FailureClass.DEPENDENCY_OUTAGE),
        ("operation timed out", FailureClass.TIMEOUT),
        ("429 rate limit exceeded", FailureClass.RATE_LIMITED),
        ("No space left on device", FailureClass.RESOURCE_EXHAUSTED),
        ("checksum mismatch", FailureClass.DATA_INTEGRITY),
        ("permission denied", FailureClass.SECURITY),
        ("unexpected value", FailureClass.PERMANENT),
    ],
)
def test_messages_classify(message, expected):
    assert classify(message).failure_class is expected


def test_transient_retries_within_budget_then_escalates():
    failure = classify("connection reset by peer")

    assert decide(failure, attempt=0, max_attempts=3) is RetryDecision.RETRY
    assert decide(failure, attempt=2, max_attempts=3) is RetryDecision.RETRY
    assert decide(failure, attempt=3, max_attempts=3) is RetryDecision.ESCALATE


def test_rate_limited_retries_only_through_backoff():
    failure = classify("too many requests")

    assert failure.retryable is True
    assert decide(failure, attempt=0, max_attempts=2) is RetryDecision.RETRY


@pytest.mark.parametrize(
    "failure_class",
    [FailureClass.SECURITY, FailureClass.DATA_INTEGRITY, FailureClass.PERMANENT],
)
def test_non_retryable_classes_fail_immediately(failure_class):
    failure = Failure(failure_class, "boom")

    assert decide(failure, attempt=0, max_attempts=5) is RetryDecision.FAIL


def test_resource_exhaustion_is_escalated_not_retried():
    failure = classify("out of memory")

    assert decide(failure, attempt=0, max_attempts=5) is RetryDecision.ESCALATE


def test_failure_defaults_to_known_outcome():
    assert Failure(FailureClass.TRANSIENT, "x").outcome_known is True


def test_unmatched_status_falls_through_to_message_rules():
    failure = classify("connection refused", status_code=404)

    assert failure.failure_class is FailureClass.DEPENDENCY_OUTAGE


def test_unmatched_message_is_permanent():
    assert classify("syntax error in plan").failure_class is FailureClass.PERMANENT


def test_flagged_timeout_is_a_timeout_even_without_keywords():
    assert (
        classify("call aborted", timed_out=True).failure_class is FailureClass.TIMEOUT
    )
