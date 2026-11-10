from datetime import datetime, timezone
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from adf_task import (
    Evidence,
    EvidenceResult,
    EvidenceType,
    Task,
    TaskStatus,
    can_retry,
    transition_task,
)
from adf_task.state_machine import MAX_RETRIES, InvalidTransitionError


def new_task(**overrides) -> Task:
    values = {"title": "Implement feature", "description": "Build the thing"}
    values.update(overrides)
    return Task(**values)


def passing_evidence(task: Task, **overrides) -> Evidence:
    values = {
        "subject_id": task.id,
        "evidence_type": EvidenceType.UNIT_TEST,
        "result": EvidenceResult.PASS,
        "executor": "pytest",
    }
    values.update(overrides)
    return Evidence(**values)


def ready_task() -> Task:
    task = new_task()
    task = transition_task(task, TaskStatus.PLANNED)
    return transition_task(task, TaskStatus.READY)


def executing_task() -> Task:
    return transition_task(ready_task(), TaskStatus.EXECUTING)


def verifying_task() -> Task:
    return transition_task(executing_task(), TaskStatus.VERIFYING)


def test_task_defaults_and_types():
    before = datetime.now(timezone.utc)
    task = new_task()

    assert isinstance(task.id, UUID)
    assert task.title == "Implement feature"
    assert task.description == "Build the thing"
    assert task.status is TaskStatus.CREATED
    assert task.created_at.tzinfo is timezone.utc
    assert task.updated_at.tzinfo is timezone.utc
    assert before <= task.created_at <= task.updated_at
    assert task.evidence == ()
    assert task.failure_reason is None
    assert task.retry_count == 0


def test_ids_are_unique_and_models_are_frozen():
    first = new_task()
    second = new_task()

    assert first.id != second.id
    with pytest.raises(ValidationError):
        first.status = TaskStatus.PLANNED


def test_exported_enums_and_name_based_values():
    assert [status.name for status in TaskStatus] == [
        "CREATED",
        "PLANNED",
        "READY",
        "EXECUTING",
        "VERIFYING",
        "ACCEPTED",
        "FAILED",
        "CANCELLED",
    ]
    assert TaskStatus("PLANNED") is TaskStatus.PLANNED
    assert EvidenceType("UNIT_TEST") is EvidenceType.UNIT_TEST
    assert EvidenceResult("PASS") is EvidenceResult.PASS


def test_evidence_defaults():
    task = new_task()
    evidence = passing_evidence(task)

    assert isinstance(evidence.id, UUID)
    assert evidence.subject_id == task.id
    assert evidence.evidence_type is EvidenceType.UNIT_TEST
    assert evidence.result is EvidenceResult.PASS
    assert evidence.executor == "pytest"


def test_happy_path_lifecycle_and_timestamp_updates():
    task = new_task()
    original = task

    task = transition_task(task, "planned")
    assert task.status is TaskStatus.PLANNED
    assert task.updated_at > original.updated_at
    assert task.created_at == original.created_at

    task = transition_task(task, TaskStatus.READY)
    task = transition_task(task, TaskStatus.EXECUTING)
    task = transition_task(task, TaskStatus.VERIFYING)

    evidence = passing_evidence(task)
    accepted = transition_task(task, TaskStatus.ACCEPTED, evidence=evidence)

    assert accepted.status is TaskStatus.ACCEPTED
    assert accepted.evidence == (evidence,)
    assert accepted.failure_reason is None
    assert accepted.updated_at > task.updated_at
    assert accepted.created_at == original.created_at

    # transition_task returns a new object and leaves its input untouched.
    assert task.status is TaskStatus.VERIFYING
    assert task.evidence == ()
    assert original.status is TaskStatus.CREATED


def test_acceptance_can_use_evidence_recorded_while_entering_verification():
    task = executing_task()
    evidence = passing_evidence(task)
    task = transition_task(task, TaskStatus.VERIFYING, evidence=evidence)

    accepted = transition_task(task, TaskStatus.ACCEPTED)

    assert accepted.status is TaskStatus.ACCEPTED
    assert accepted.evidence == (evidence,)


def test_acceptance_requires_passing_evidence():
    task = verifying_task()

    with pytest.raises(InvalidTransitionError, match="passing evidence"):
        transition_task(task, TaskStatus.ACCEPTED)

    failed_evidence = passing_evidence(task, result=EvidenceResult.FAIL)
    with pytest.raises(InvalidTransitionError, match="PASS result"):
        transition_task(task, TaskStatus.ACCEPTED, evidence=failed_evidence)


def test_evidence_must_belong_to_task():
    task = executing_task()
    foreign = passing_evidence(new_task())

    with pytest.raises(InvalidTransitionError, match="subject_id"):
        transition_task(task, TaskStatus.VERIFYING, evidence=foreign)


@pytest.mark.parametrize(
    ("source", "target"),
    [
        (TaskStatus.CREATED, TaskStatus.READY),
        (TaskStatus.PLANNED, TaskStatus.EXECUTING),
        (TaskStatus.READY, TaskStatus.VERIFYING),
        (TaskStatus.EXECUTING, TaskStatus.ACCEPTED),
        (TaskStatus.VERIFYING, TaskStatus.READY),
        (TaskStatus.ACCEPTED, TaskStatus.CANCELLED),
        (TaskStatus.CANCELLED, TaskStatus.PLANNED),
    ],
)
def test_invalid_transitions(source, target):
    task = new_task(status=source)
    if target is TaskStatus.ACCEPTED:
        kwargs = {"evidence": passing_evidence(task)}
    else:
        kwargs = {"failure_reason": "nope"}

    with pytest.raises(InvalidTransitionError):
        transition_task(task, target, **kwargs)


def test_same_status_is_rejected():
    with pytest.raises(InvalidTransitionError, match="already"):
        transition_task(new_task(), TaskStatus.CREATED)


def test_unknown_target_is_rejected():
    with pytest.raises(InvalidTransitionError, match="unknown target"):
        transition_task(new_task(), "does-not-exist")


def test_failure_from_execution_requires_reason_or_evidence():
    task = executing_task()

    with pytest.raises(InvalidTransitionError, match="failure"):
        transition_task(task, TaskStatus.FAILED)

    failed = transition_task(task, TaskStatus.FAILED, failure_reason="build broke")
    assert failed.status is TaskStatus.FAILED
    assert failed.failure_reason == "build broke"


def test_failure_from_verification_with_failing_evidence():
    task = verifying_task()
    evidence = passing_evidence(task, result=EvidenceResult.ERROR)

    failed = transition_task(task, TaskStatus.FAILED, evidence=evidence)

    assert failed.status is TaskStatus.FAILED
    assert failed.evidence == (evidence,)
    assert failed.failure_reason is None


def test_failure_cannot_be_caused_by_passing_evidence():
    task = verifying_task()

    with pytest.raises(InvalidTransitionError, match="passing evidence"):
        transition_task(
            task,
            TaskStatus.FAILED,
            evidence=passing_evidence(task),
        )


def test_failure_reason_only_allowed_for_failed_state():
    task = executing_task()

    with pytest.raises(InvalidTransitionError, match="only valid"):
        transition_task(task, TaskStatus.VERIFYING, failure_reason="not relevant")


@pytest.mark.parametrize(
    "source",
    [
        TaskStatus.CREATED,
        TaskStatus.PLANNED,
        TaskStatus.READY,
        TaskStatus.EXECUTING,
        TaskStatus.VERIFYING,
        TaskStatus.FAILED,
    ],
)
def test_active_and_failed_tasks_can_be_cancelled(source):
    task = new_task(status=source)
    cancelled = transition_task(task, TaskStatus.CANCELLED)
    assert cancelled.status is TaskStatus.CANCELLED
    assert task.status is source


def test_cancelled_and_accepted_are_terminal():
    for status in (TaskStatus.CANCELLED, TaskStatus.ACCEPTED):
        task = new_task(status=status)
        with pytest.raises(InvalidTransitionError):
            transition_task(task, TaskStatus.CANCELLED)


def test_can_retry_boundaries():
    assert MAX_RETRIES == 3
    assert can_retry(0) is True
    assert can_retry(1) is True
    assert can_retry(2) is True
    assert can_retry(3) is False
    assert can_retry(4) is False

    with pytest.raises(ValueError):
        can_retry(-1)
    with pytest.raises(TypeError):
        can_retry("0")
    with pytest.raises(TypeError):
        can_retry(True)


def test_retry_lifecycle_and_limit():
    task = executing_task()

    for used_retries in range(MAX_RETRIES):
        failed = transition_task(task, TaskStatus.FAILED, failure_reason="flaky")
        assert failed.retry_count == used_retries

        task = transition_task(failed, TaskStatus.READY)
        assert task.status is TaskStatus.READY
        assert task.retry_count == used_retries + 1
        assert task.failure_reason is None
        task = transition_task(task, TaskStatus.EXECUTING)

    failed = transition_task(task, TaskStatus.FAILED, failure_reason="still flaky")
    assert failed.retry_count == MAX_RETRIES
    with pytest.raises(InvalidTransitionError, match="retry limit"):
        transition_task(failed, TaskStatus.READY)

    # A retry-exhausted task may still be cancelled.
    cancelled = transition_task(failed, TaskStatus.CANCELLED)
    assert cancelled.status is TaskStatus.CANCELLED


def test_evidence_can_be_supplied_as_a_mapping():
    task = executing_task()
    payload = {
        "subject_id": str(task.id),
        "evidence_type": "BUILD_RESULT",
        "result": "PASS",
        "executor": "ci",
    }

    verifying = transition_task(task, TaskStatus.VERIFYING, evidence=payload)

    assert verifying.evidence[0].evidence_type is EvidenceType.BUILD_RESULT
    assert verifying.evidence[0].result is EvidenceResult.PASS


def test_models_reject_invalid_or_extra_fields():
    with pytest.raises(ValidationError):
        new_task(title="")
    with pytest.raises(ValidationError):
        new_task(unknown="field")
    with pytest.raises(ValidationError):
        passing_evidence(new_task(), executor="")
