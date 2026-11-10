import pytest

from adf.core.state_machine import (
    ALLOWED_TRANSITIONS,
    InvalidTransitionError,
    MissingEvidenceError,
    MissingFailureReasonError,
    Transition,
    transition_task,
)
from adf.models.evidence import Evidence, EvidenceResult, EvidenceType
from adf.models.task import Task, TaskStatus


def build_evidence(subject_id, result=EvidenceResult.PASS) -> Evidence:

    return Evidence(
        subject_id=subject_id,
        evidence_type=EvidenceType.UNIT_TEST,
        result=result,
        executor="pytest",
    )


def drive_to(task: Task, *targets: TaskStatus, **kwargs) -> Task:

    for target in targets:
        task = transition_task(task, target, **kwargs)

    return task


def test_valid_transition():

    task = Task(
        title="Create expense API",
    )

    planned = transition_task(
        task,
        TaskStatus.PLANNED,
    )

    assert planned.status == TaskStatus.PLANNED


def test_transition_returns_a_new_task():

    task = Task(title="Create expense API")

    planned = transition_task(task, TaskStatus.PLANNED)

    assert planned is not task
    assert task.status == TaskStatus.CREATED
    assert planned.updated_at >= task.updated_at


def test_invalid_transition():

    task = Task(
        title="Create expense API",
    )

    with pytest.raises(InvalidTransitionError):
        transition_task(
            task,
            TaskStatus.ACCEPTED,
        )


def test_unknown_target_state_is_rejected():

    task = Task(title="Create expense API")

    with pytest.raises(InvalidTransitionError, match="CREATED -> READY"):
        transition_task(task, TaskStatus.READY)


def test_string_target_is_normalized_to_task_status():

    task = Task(title="Create expense API")

    planned = transition_task(task, "PLANNED")

    assert planned.status is TaskStatus.PLANNED


def test_unknown_string_target_is_rejected():

    task = Task(title="Create expense API")

    with pytest.raises(InvalidTransitionError, match="Unknown target state"):
        transition_task(task, "NOT_A_STATUS")


def test_untyped_target_is_rejected():

    task = Task(title="Create expense API")

    with pytest.raises(InvalidTransitionError, match="Unknown target state"):
        transition_task(task, 42)


def test_cancelled_is_terminal():

    task = Task(title="Create expense API")

    cancelled = transition_task(task, TaskStatus.CANCELLED)

    for target in TaskStatus:
        if target is TaskStatus.CANCELLED:
            continue
        with pytest.raises(InvalidTransitionError):
            transition_task(cancelled, target)


def test_accepted_is_terminal_at_runtime():

    accepted = Task.rehydrate({"title": "Create expense API", "status": "ACCEPTED"})

    for target in TaskStatus:
        with pytest.raises(InvalidTransitionError):
            transition_task(accepted, target)


def test_acceptance_requires_evidence():

    task = Task(
        title="Create expense API",
    )

    with pytest.raises(InvalidTransitionError):
        transition_task(
            task,
            TaskStatus.ACCEPTED,
        )


def test_verifying_without_evidence_is_rejected():

    task = Task(
        title="Create expense API",
        status=TaskStatus.VERIFYING,
    )

    with pytest.raises(MissingEvidenceError):
        transition_task(
            task,
            TaskStatus.ACCEPTED,
            evidence=[],
        )


def test_acceptance_without_evidence_argument_is_rejected():

    task = Task(title="Create expense API", status=TaskStatus.VERIFYING)

    with pytest.raises(MissingEvidenceError):
        transition_task(task, TaskStatus.ACCEPTED)


def test_string_target_cannot_bypass_evidence_gate():

    task = Task(title="Create expense API", status=TaskStatus.VERIFYING)

    with pytest.raises(MissingEvidenceError):
        transition_task(task, "ACCEPTED")


def test_acceptance_with_string_target_returns_task_status():

    task = Task(title="Create expense API", status=TaskStatus.VERIFYING)

    accepted = transition_task(task, "ACCEPTED", evidence=[build_evidence(task.id)])

    assert accepted.status is TaskStatus.ACCEPTED


def test_acceptance_with_passing_evidence():

    task = Task(
        title="Create expense API",
        status=TaskStatus.VERIFYING,
    )

    evidence = build_evidence(task.id)

    accepted = transition_task(
        task,
        TaskStatus.ACCEPTED,
        evidence=[evidence],
    )

    assert accepted.status == TaskStatus.ACCEPTED


def test_acceptance_rejects_wrong_subject_evidence():

    task = Task(
        title="Create expense API",
        status=TaskStatus.VERIFYING,
    )

    evidence = build_evidence(Task(title="Another task").id)

    with pytest.raises(MissingEvidenceError):
        transition_task(
            task,
            TaskStatus.ACCEPTED,
            evidence=[evidence],
        )


def test_acceptance_rejects_failing_evidence():

    task = Task(
        title="Create expense API",
        status=TaskStatus.VERIFYING,
    )

    failing = build_evidence(task.id, result=EvidenceResult.FAIL)
    error = build_evidence(task.id, result=EvidenceResult.ERROR)

    with pytest.raises(MissingEvidenceError):
        transition_task(
            task,
            TaskStatus.ACCEPTED,
            evidence=[failing, error],
        )


def test_acceptance_accepts_one_passing_among_many():

    task = Task(
        title="Create expense API",
        status=TaskStatus.VERIFYING,
    )

    evidence = [
        build_evidence(task.id, result=EvidenceResult.FAIL),
        build_evidence(task.id, result=EvidenceResult.PASS),
    ]

    accepted = transition_task(task, TaskStatus.ACCEPTED, evidence=evidence)

    assert accepted.status == TaskStatus.ACCEPTED


def test_failure_requires_reason():

    task = Task(
        title="Create expense API",
        status=TaskStatus.EXECUTING,
    )

    with pytest.raises(MissingFailureReasonError):
        transition_task(
            task,
            TaskStatus.FAILED,
        )


def test_failure_rejects_blank_reason():

    task = Task(
        title="Create expense API",
        status=TaskStatus.EXECUTING,
    )

    with pytest.raises(MissingFailureReasonError):
        transition_task(
            task,
            TaskStatus.FAILED,
            failure_reason="   ",
        )


def test_failure_with_reason():

    task = Task(
        title="Create expense API",
        status=TaskStatus.EXECUTING,
    )

    failed = transition_task(
        task,
        TaskStatus.FAILED,
        failure_reason="Unit tests failed",
    )

    assert failed.status == TaskStatus.FAILED


def test_failed_task_can_be_replanned_after_recovery():

    task = Task(
        title="Create expense API",
        status=TaskStatus.EXECUTING,
    )

    failed = transition_task(
        task,
        TaskStatus.FAILED,
        failure_reason="Unit tests failed",
    )

    ready = transition_task(failed, TaskStatus.READY)

    assert ready.status == TaskStatus.READY


def test_full_happy_path():

    task = Task(title="Create expense API")

    task = drive_to(
        task,
        TaskStatus.PLANNED,
        TaskStatus.READY,
        TaskStatus.EXECUTING,
        TaskStatus.VERIFYING,
    )

    accepted = transition_task(
        task,
        TaskStatus.ACCEPTED,
        evidence=[build_evidence(task.id)],
    )

    assert accepted.status == TaskStatus.ACCEPTED


def test_transition_table_matches_documented_flow():

    assert ALLOWED_TRANSITIONS == {
        Transition(TaskStatus.CREATED, TaskStatus.PLANNED),
        Transition(TaskStatus.CREATED, TaskStatus.CANCELLED),
        Transition(TaskStatus.PLANNED, TaskStatus.READY),
        Transition(TaskStatus.PLANNED, TaskStatus.CANCELLED),
        Transition(TaskStatus.READY, TaskStatus.EXECUTING),
        Transition(TaskStatus.READY, TaskStatus.CANCELLED),
        Transition(TaskStatus.EXECUTING, TaskStatus.VERIFYING),
        Transition(TaskStatus.EXECUTING, TaskStatus.FAILED),
        Transition(TaskStatus.VERIFYING, TaskStatus.ACCEPTED),
        Transition(TaskStatus.VERIFYING, TaskStatus.FAILED),
        Transition(TaskStatus.FAILED, TaskStatus.READY),
    }


def test_terminal_states_have_no_outgoing_transitions():

    for source in (TaskStatus.ACCEPTED, TaskStatus.CANCELLED):
        outgoing = {tr.target for tr in ALLOWED_TRANSITIONS if tr.source is source}
        assert outgoing == set()
