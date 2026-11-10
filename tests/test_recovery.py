from dataclasses import FrozenInstanceError

import pytest

from adf.harness.recovery import (
    FailureCategory,
    FailureRecord,
    RetryPolicy,
    classify_failure,
    record_failure,
    should_retry,
)


def test_transient_failure_can_retry():
    assert should_retry(FailureCategory.TRANSIENT, 1, RetryPolicy(max_attempts=3))


def test_security_failure_never_auto_retries():
    assert not should_retry(FailureCategory.SECURITY, 1, RetryPolicy(max_attempts=3))


def test_retry_limit_is_enforced():
    assert not should_retry(FailureCategory.TRANSIENT, 3, RetryPolicy(max_attempts=3))


def test_policy_rejects_non_positive_attempts():
    with pytest.raises(ValueError, match="max_attempts"):
        RetryPolicy(max_attempts=0)


def test_only_configured_categories_are_retryable():
    policy = RetryPolicy(
        max_attempts=5,
        retryable_categories=(FailureCategory.TRANSIENT,),
    )

    assert should_retry(FailureCategory.TRANSIENT, 1, policy)
    assert not should_retry(FailureCategory.CODE_DEFECT, 1, policy)


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("connection timed out", FailureCategory.TRANSIENT),
        ("docker daemon is not running", FailureCategory.ENVIRONMENT),
        ("1 failed, assertion error", FailureCategory.CODE_DEFECT),
        ("requirements contradict each other", FailureCategory.SPECIFICATION),
        ("permission denied (401)", FailureCategory.AUTHORIZATION),
        ("critical vulnerability CVE-2026-0001", FailureCategory.SECURITY),
        ("disk quota exceeded", FailureCategory.RESOURCE),
    ],
)
def test_failure_classification(message, expected):
    assert classify_failure(message) is expected


def test_unknown_failure_defaults_to_code_defect():
    assert classify_failure("something odd happened") is FailureCategory.CODE_DEFECT


def test_record_failure_captures_the_required_fields():
    record = record_failure(
        execution_id="exec-1",
        task_id="ADF-W3-001",
        category=FailureCategory.CODE_DEFECT,
        error_message="assertion failed",
        last_successful_step="EXECUTING",
        git_commit="abc1234",
        changed_files=("src/adf/harness/evidence.py",),
        retry_count=1,
        recovery_action="re-run targeted tests",
    )

    assert isinstance(record, FailureRecord)
    assert record.task_id == "ADF-W3-001"
    assert record.category is FailureCategory.CODE_DEFECT
    assert record.new_verification_result is None


def test_failure_record_is_frozen():
    record = record_failure(
        execution_id="exec-1",
        task_id="ADF-W3-001",
        category=FailureCategory.TRANSIENT,
        error_message="timeout",
        last_successful_step="EXECUTING",
        git_commit="abc1234",
        changed_files=(),
        retry_count=0,
        recovery_action="retry",
    )

    with pytest.raises(FrozenInstanceError):
        record.retry_count = 5
