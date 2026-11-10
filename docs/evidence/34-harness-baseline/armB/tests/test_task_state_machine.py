"""Acceptance tests for the adf_task workflow state machine."""

from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError

from adf_task import (
    ALLOWED_TRANSITIONS,
    MAX_RETRIES,
    Evidence,
    EvidenceResult,
    EvidenceType,
    InvalidTransitionError,
    MissingEvidenceError,
    MissingFailureReasonError,
    Task,
    TaskStatus,
    can_retry,
    transition_task,
)

ALL_STATUSES = list(TaskStatus)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_task(**overrides: object) -> Task:
    data: dict[str, object] = {"title": "A valid task title"}
    data.update(overrides)
    return Task(**data)  # type: ignore[arg-type]


def advance(task: Task, *targets: TaskStatus) -> Task:
    for target in targets:
        task = transition_task(task, target)
    return task


def task_in(status: TaskStatus) -> Task:
    """Build a Task already sitting in *status* via legal transitions."""
    if status is TaskStatus.CREATED:
        return make_task()
    if status is TaskStatus.CANCELLED:
        return advance(make_task(), TaskStatus.CANCELLED)
    if status is TaskStatus.PLANNED:
        return advance(make_task(), TaskStatus.PLANNED)
    if status is TaskStatus.READY:
        return advance(make_task(), TaskStatus.PLANNED, TaskStatus.READY)
    if status is TaskStatus.EXECUTING:
        return advance(
            make_task(),
            TaskStatus.PLANNED,
            TaskStatus.READY,
            TaskStatus.EXECUTING,
        )
    if status is TaskStatus.VERIFYING:
        return advance(
            make_task(),
            TaskStatus.PLANNED,
            TaskStatus.READY,
            TaskStatus.EXECUTING,
            TaskStatus.VERIFYING,
        )
    if status is TaskStatus.FAILED:
        return transition_task(
            task_in(TaskStatus.EXECUTING),
            TaskStatus.FAILED,
            failure_reason="executor crashed",
        )
    if status is TaskStatus.ACCEPTED:
        verifying = task_in(TaskStatus.VERIFYING)
        return transition_task(
            verifying,
            TaskStatus.ACCEPTED,
            evidence=passing_evidence(verifying),
        )
    raise AssertionError(f"unhandled status {status}")


def passing_evidence(
    task: Task | None = None,
    *,
    subject_id: object | None = None,
    result: EvidenceResult = EvidenceResult.PASS,
) -> Evidence:
    if subject_id is None:
        subject_id = task.id if task is not None else uuid4()
    return Evidence(
        subject_id=subject_id,  # type: ignore[arg-type]
        evidence_type=EvidenceType.UNIT_TEST,
        result=result,
        executor="pytest",
    )


# ---------------------------------------------------------------------------
# AC1: title length validation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("title", ["", "ab"])
def test_ac01_empty_or_two_char_title_raises_validation_error(title: str) -> None:
    with pytest.raises(ValidationError):
        Task(title=title)


def test_ac01_title_boundaries() -> None:
    assert len(make_task(title="abc").title) == 3
    assert len(make_task(title="x" * 200).title) == 200
    with pytest.raises(ValidationError):
        Task(title="x" * 201)


# ---------------------------------------------------------------------------
# AC2: frozen model
# ---------------------------------------------------------------------------


def test_ac02_assigning_status_raises_validation_error() -> None:
    task = make_task()
    with pytest.raises(ValidationError):
        task.status = TaskStatus.PLANNED  # type: ignore[misc]


def test_ac02_assigning_any_field_raises_validation_error() -> None:
    task = make_task()
    with pytest.raises(ValidationError):
        task.title = "changed"  # type: ignore[misc]


# ---------------------------------------------------------------------------
# AC3: extra="forbid"
# ---------------------------------------------------------------------------


def test_ac03_unknown_keyword_raises_validation_error() -> None:
    with pytest.raises(ValidationError) as exc_info:
        Task(title="A valid title", not_a_field=True)  # type: ignore[call-arg]
    assert "extra_forbidden" in str(exc_info.value)


def test_ac03_evidence_unknown_keyword_raises_validation_error() -> None:
    with pytest.raises(ValidationError):
        Evidence(
            subject_id=uuid4(),
            evidence_type=EvidenceType.UNIT_TEST,
            result=EvidenceResult.PASS,
            executor="pytest",
            bogus=True,  # type: ignore[call-arg]
        )


# ---------------------------------------------------------------------------
# AC4: CREATED -> ACCEPTED is not allowed
# ---------------------------------------------------------------------------


def test_ac04_created_to_accepted_raises_invalid_transition() -> None:
    task = make_task()
    with pytest.raises(InvalidTransitionError):
        transition_task(task, TaskStatus.ACCEPTED)


# ---------------------------------------------------------------------------
# AC5/AC6/AC7: ACCEPTED requires a PASS evidence for this task
# ---------------------------------------------------------------------------


def test_ac05_verifying_to_accepted_without_evidence_raises() -> None:
    task = task_in(TaskStatus.VERIFYING)
    with pytest.raises(MissingEvidenceError):
        transition_task(task, TaskStatus.ACCEPTED)


def test_ac05_empty_evidence_list_raises() -> None:
    task = task_in(TaskStatus.VERIFYING)
    with pytest.raises(MissingEvidenceError):
        transition_task(task, TaskStatus.ACCEPTED, evidence=[])


def test_ac06_evidence_for_another_task_raises() -> None:
    task = task_in(TaskStatus.VERIFYING)
    foreign = passing_evidence(subject_id=uuid4())
    with pytest.raises(MissingEvidenceError):
        transition_task(task, TaskStatus.ACCEPTED, evidence=[foreign])


def test_ac06_non_pass_evidence_for_this_task_raises() -> None:
    task = task_in(TaskStatus.VERIFYING)
    with pytest.raises(MissingEvidenceError):
        transition_task(
            task,
            TaskStatus.ACCEPTED,
            evidence=passing_evidence(task, result=EvidenceResult.FAIL),
        )


def test_ac06_mixed_evidence_does_not_count_foreign_pass() -> None:
    task = task_in(TaskStatus.VERIFYING)
    foreign_pass = passing_evidence(subject_id=uuid4())
    own_fail = passing_evidence(task, result=EvidenceResult.FAIL)
    with pytest.raises(MissingEvidenceError):
        transition_task(task, TaskStatus.ACCEPTED, evidence=[foreign_pass, own_fail])


def test_ac07_pass_evidence_for_this_task_succeeds() -> None:
    task = task_in(TaskStatus.VERIFYING)
    evidence = passing_evidence(task)

    accepted = transition_task(task, TaskStatus.ACCEPTED, evidence=[evidence])

    assert accepted.status is TaskStatus.ACCEPTED
    assert isinstance(accepted.status, TaskStatus)
    assert accepted.id == task.id
    assert accepted is not task
    # Input task is untouched.
    assert task.status is TaskStatus.VERIFYING
    # Timestamp bookkeeping.
    assert accepted.created_at == task.created_at
    assert accepted.updated_at >= task.updated_at


def test_ac07_accepts_single_evidence_instance() -> None:
    task = task_in(TaskStatus.VERIFYING)
    accepted = transition_task(task, TaskStatus.ACCEPTED, evidence=passing_evidence(task))
    assert accepted.status is TaskStatus.ACCEPTED


# ---------------------------------------------------------------------------
# AC8: FAILED requires a failing transition with a reason
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("reason", [None, "", "   ", "\t\n"])
def test_ac08_failed_without_reason_raises(reason: str | None) -> None:
    task = task_in(TaskStatus.EXECUTING)
    with pytest.raises(MissingFailureReasonError):
        transition_task(task, TaskStatus.FAILED, failure_reason=reason)


def test_ac08_failed_from_verifying_also_requires_reason() -> None:
    task = task_in(TaskStatus.VERIFYING)
    with pytest.raises(MissingFailureReasonError):
        transition_task(task, TaskStatus.FAILED)


def test_ac08_failed_with_reason_succeeds() -> None:
    task = task_in(TaskStatus.EXECUTING)
    failed = transition_task(task, TaskStatus.FAILED, failure_reason="test suite failed")
    assert failed.status is TaskStatus.FAILED
    assert task.status is TaskStatus.EXECUTING


# ---------------------------------------------------------------------------
# AC9: FAILED -> READY recovery
# ---------------------------------------------------------------------------


def test_ac09_failed_to_ready_is_allowed() -> None:
    executing = task_in(TaskStatus.EXECUTING)
    failed = transition_task(executing, TaskStatus.FAILED, failure_reason="boom")

    recovered = transition_task(failed, TaskStatus.READY)

    assert recovered.status is TaskStatus.READY
    assert failed.status is TaskStatus.FAILED


def test_ac09_recovery_path_can_execute_again() -> None:
    failed = task_in(TaskStatus.FAILED)
    retried = advance(failed, TaskStatus.READY, TaskStatus.EXECUTING)
    assert retried.status is TaskStatus.EXECUTING


# ---------------------------------------------------------------------------
# AC10: retry budget
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("n", [0, 1, 2])
def test_ac10_can_retry_true(n: int) -> None:
    assert can_retry(n) is True


@pytest.mark.parametrize("n", [3, 100])
def test_ac10_can_retry_false(n: int) -> None:
    assert can_retry(n) is False


def test_ac10_max_retries_and_negative_counts() -> None:
    assert MAX_RETRIES == 3
    assert can_retry(-1) is False


# ---------------------------------------------------------------------------
# AC11: string targets
# ---------------------------------------------------------------------------


def test_ac11_string_target_is_accepted_and_coerced_to_enum() -> None:
    task = make_task()
    planned = transition_task(task, "PLANNED")

    assert planned.status is TaskStatus.PLANNED
    assert isinstance(planned.status, TaskStatus)
    assert task.status is TaskStatus.CREATED


def test_ac11_unknown_target_string_raises_invalid_transition() -> None:
    task = make_task()
    with pytest.raises(InvalidTransitionError):
        transition_task(task, "NOT_A_STATUS")


def test_ac11_unknown_target_from_terminal_state_raises_invalid_transition() -> None:
    task = task_in(TaskStatus.ACCEPTED)
    with pytest.raises(InvalidTransitionError):
        transition_task(task, "NOT_A_STATUS")


# ---------------------------------------------------------------------------
# AC12: terminal states have no outgoing transitions
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("target", ALL_STATUSES)
def test_ac12_accepted_has_no_outgoing_transitions(target: TaskStatus) -> None:
    accepted = task_in(TaskStatus.ACCEPTED)
    with pytest.raises(InvalidTransitionError):
        transition_task(accepted, target)


@pytest.mark.parametrize("target", ALL_STATUSES)
def test_cancelled_has_no_outgoing_transitions(target: TaskStatus) -> None:
    cancelled = task_in(TaskStatus.CANCELLED)
    with pytest.raises(InvalidTransitionError):
        transition_task(cancelled, target)


# ---------------------------------------------------------------------------
# Closed whitelist: every pair not in the whitelist is rejected
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("current", ALL_STATUSES)
@pytest.mark.parametrize("target", ALL_STATUSES)
def test_every_non_whitelisted_transition_raises(
    current: TaskStatus, target: TaskStatus
) -> None:
    if target in ALLOWED_TRANSITIONS[current]:
        pytest.skip("whitelisted transition covered elsewhere")

    task = task_in(current)
    with pytest.raises(InvalidTransitionError):
        # Supply inputs that would otherwise satisfy the ACCEPTED/FAILED guards,
        # proving the whitelist itself does the rejecting.
        transition_task(
            task,
            target,
            evidence=[passing_evidence(task)],
            failure_reason="valid reason",
        )


def test_whitelist_contents_are_exactly_the_contract() -> None:
    expected = {
        (TaskStatus.CREATED, TaskStatus.PLANNED),
        (TaskStatus.CREATED, TaskStatus.CANCELLED),
        (TaskStatus.PLANNED, TaskStatus.READY),
        (TaskStatus.PLANNED, TaskStatus.CANCELLED),
        (TaskStatus.READY, TaskStatus.EXECUTING),
        (TaskStatus.READY, TaskStatus.CANCELLED),
        (TaskStatus.EXECUTING, TaskStatus.VERIFYING),
        (TaskStatus.EXECUTING, TaskStatus.FAILED),
        (TaskStatus.VERIFYING, TaskStatus.ACCEPTED),
        (TaskStatus.VERIFYING, TaskStatus.FAILED),
        (TaskStatus.FAILED, TaskStatus.READY),
    }
    actual = {
        (current, target)
        for current, targets in ALLOWED_TRANSITIONS.items()
        for target in targets
    }
    assert actual == expected


# ---------------------------------------------------------------------------
# Immutability / data contract details
# ---------------------------------------------------------------------------


def test_transition_does_not_mutate_original_on_failure() -> None:
    task = task_in(TaskStatus.VERIFYING)
    before = task.model_dump()

    with pytest.raises(MissingEvidenceError):
        transition_task(task, TaskStatus.ACCEPTED)

    assert task.model_dump() == before
    assert task.status is TaskStatus.VERIFYING


def test_updated_at_advances_after_transition() -> None:
    task = make_task()
    later = transition_task(task, TaskStatus.PLANNED)
    assert later.updated_at >= task.updated_at
    assert later.updated_at - task.updated_at < timedelta(minutes=5)


def test_defaults_and_types() -> None:
    task = make_task()
    assert task.status is TaskStatus.CREATED
    assert task.description == ""
    assert task.acceptance_criteria == ()
    assert task.dependency_ids == ()
    assert task.created_at.tzinfo is not None
    assert task.updated_at.tzinfo is not None


def test_evidence_defaults() -> None:
    task = make_task()
    evidence = Evidence(
        subject_id=task.id,
        evidence_type=EvidenceType.SECURITY_SCAN,
        result=EvidenceResult.PASS,
        executor="scanner",
    )
    assert evidence.report_uri is None
    assert evidence.integrity_hash is None
    assert evidence.observed_at.tzinfo is not None


def test_exports_are_importable_from_package_root() -> None:
    import adf_task

    for name in (
        "TaskStatus",
        "Task",
        "Evidence",
        "EvidenceResult",
        "EvidenceType",
        "transition_task",
        "can_retry",
    ):
        assert hasattr(adf_task, name), name
