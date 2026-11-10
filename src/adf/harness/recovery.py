"""Failure classification, bounded retry and failure records (Week 3 §11)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class FailureCategory(StrEnum):
    TRANSIENT = "TRANSIENT"
    ENVIRONMENT = "ENVIRONMENT"
    CODE_DEFECT = "CODE_DEFECT"
    SPECIFICATION = "SPECIFICATION"
    AUTHORIZATION = "AUTHORIZATION"
    SECURITY = "SECURITY"
    RESOURCE = "RESOURCE"


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3

    retryable_categories: tuple[FailureCategory, ...] = (FailureCategory.TRANSIENT,)

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be at least 1.")


def should_retry(
    category: FailureCategory,
    attempt: int,
    policy: RetryPolicy,
) -> bool:
    if attempt >= policy.max_attempts:
        return False

    return category in policy.retryable_categories


_KEYWORDS: tuple[tuple[FailureCategory, tuple[str, ...]], ...] = (
    (FailureCategory.SECURITY, ("cve", "vulnerab", "security")),
    (
        FailureCategory.AUTHORIZATION,
        ("permission denied", "401", "403", "unauthor"),
    ),
    (
        FailureCategory.RESOURCE,
        ("disk", "quota", "budget", "no space", "out of memory"),
    ),
    (FailureCategory.ENVIRONMENT, ("docker", "not installed", "command not found")),
    (FailureCategory.TRANSIENT, ("timeout", "timed out", "connection", "rate limit")),
    (FailureCategory.SPECIFICATION, ("contradict", "ambiguous", "requirement")),
)


def classify_failure(message: str) -> FailureCategory:
    """Map a failure message to a category; unknown messages are code defects."""

    lowered = message.lower()

    for category, keywords in _KEYWORDS:
        if any(keyword in lowered for keyword in keywords):
            return category

    return FailureCategory.CODE_DEFECT


@dataclass(frozen=True)
class FailureRecord:
    execution_id: str
    task_id: str
    category: FailureCategory
    error_message: str
    last_successful_step: str
    git_commit: str
    changed_files: tuple[str, ...]
    retry_count: int
    recovery_action: str
    new_verification_result: str | None = None


def record_failure(
    execution_id: str,
    task_id: str,
    category: FailureCategory,
    error_message: str,
    last_successful_step: str,
    git_commit: str,
    changed_files: tuple[str, ...],
    retry_count: int,
    recovery_action: str,
    new_verification_result: str | None = None,
) -> FailureRecord:
    return FailureRecord(
        execution_id=execution_id,
        task_id=task_id,
        category=category,
        error_message=error_message,
        last_successful_step=last_successful_step,
        git_commit=git_commit,
        changed_files=changed_files,
        retry_count=retry_count,
        recovery_action=recovery_action,
        new_verification_result=new_verification_result,
    )
