import pytest

from adf.harness.evidence import EvidenceRecord
from adf.harness.execution import (
    ALLOWED_TRANSITIONS,
    ExecutionStatus,
    InvalidExecutionTransition,
    MissingExecutionEvidence,
    create_execution,
    transition_execution,
)


def evidence_for(task_id: str, status: str = "PASSED") -> EvidenceRecord:
    return EvidenceRecord(
        evidence_id="e1",
        task_id=task_id,
        criterion_id="AC-W3-002",
        evidence_type="TEST",
        command=["python", "-m", "pytest", "-q"],
        exit_code=0 if status == "PASSED" else 1,
        status=status,
        stdout="",
        stderr="",
        timestamp="2026-01-01T00:00:00+00:00",
        artifact_ref=None,
        digest="0" * 64,
        verifier="adf-verifier",
    )


def drive(record, *statuses, **kwargs):
    for status in statuses:
        record = transition_execution(record, status, **kwargs)
    return record


def test_new_execution_starts_planned():
    record = create_execution("ADF-W3-001")

    assert record.status is ExecutionStatus.PLANNED


def test_happy_path_reaches_accepted():
    record = drive(
        create_execution("ADF-W3-001"),
        ExecutionStatus.AUTHORIZED,
        ExecutionStatus.EXECUTING,
        ExecutionStatus.VERIFYING,
        ExecutionStatus.VERIFIED,
    )

    accepted = transition_execution(
        record,
        ExecutionStatus.ACCEPTED,
        evidence=[evidence_for("ADF-W3-001")],
    )

    assert accepted.status is ExecutionStatus.ACCEPTED


def test_executing_cannot_jump_to_accepted():
    record = drive(
        create_execution("ADF-W3-001"),
        ExecutionStatus.AUTHORIZED,
        ExecutionStatus.EXECUTING,
    )

    with pytest.raises(InvalidExecutionTransition):
        transition_execution(record, ExecutionStatus.ACCEPTED)


def test_verified_can_be_accepted():
    assert ExecutionStatus.ACCEPTED in ALLOWED_TRANSITIONS[ExecutionStatus.VERIFIED]


def test_accepted_is_terminal():
    assert ALLOWED_TRANSITIONS[ExecutionStatus.ACCEPTED] == set()


def test_accepted_requires_passing_evidence_for_this_task():
    record = drive(
        create_execution("ADF-W3-001"),
        ExecutionStatus.AUTHORIZED,
        ExecutionStatus.EXECUTING,
        ExecutionStatus.VERIFYING,
        ExecutionStatus.VERIFIED,
    )

    with pytest.raises(MissingExecutionEvidence):
        transition_execution(
            record,
            ExecutionStatus.ACCEPTED,
            evidence=[evidence_for("OTHER-TASK")],
        )

    with pytest.raises(MissingExecutionEvidence):
        transition_execution(
            record,
            ExecutionStatus.ACCEPTED,
            evidence=[evidence_for("ADF-W3-001", status="FAILED")],
        )


def test_failed_requires_a_reason():
    record = drive(
        create_execution("ADF-W3-001"),
        ExecutionStatus.AUTHORIZED,
        ExecutionStatus.EXECUTING,
    )

    with pytest.raises(ValueError, match="reason"):
        transition_execution(record, ExecutionStatus.FAILED)


def test_failure_then_recovery_then_execution():
    record = drive(
        create_execution("ADF-W3-001"),
        ExecutionStatus.AUTHORIZED,
        ExecutionStatus.EXECUTING,
    )
    failed = transition_execution(
        record, ExecutionStatus.FAILED, failure_reason="tests red"
    )
    recovery = transition_execution(failed, ExecutionStatus.RECOVERY)
    again = transition_execution(recovery, ExecutionStatus.EXECUTING)

    assert again.status is ExecutionStatus.EXECUTING


def test_unknown_target_is_rejected():
    record = create_execution("ADF-W3-001")

    with pytest.raises(InvalidExecutionTransition):
        transition_execution(record, "ACCEPTED")


def test_string_target_is_normalised():
    record = transition_execution(create_execution("ADF-W3-001"), "AUTHORIZED")

    assert isinstance(record.status, ExecutionStatus)


def test_transition_does_not_mutate_the_input():
    record = create_execution("ADF-W3-001")
    transition_execution(record, ExecutionStatus.AUTHORIZED)

    assert record.status is ExecutionStatus.PLANNED


def test_unknown_status_string_is_rejected():
    record = create_execution("ADF-W3-001")

    with pytest.raises(InvalidExecutionTransition, match="Unknown execution status"):
        transition_execution(record, "NOT_A_STATUS")
