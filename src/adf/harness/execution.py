"""Execution state for a harness run (Week 3 section 10).

VERIFIED is not ACCEPTED: the accept transition needs passing evidence bound to
the same task, exactly like the Week 1 task machine.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, ConfigDict

from adf.harness.evidence import EvidenceRecord


class ExecutionStatus(StrEnum):
    PLANNED = "PLANNED"
    AUTHORIZED = "AUTHORIZED"
    EXECUTING = "EXECUTING"
    VERIFYING = "VERIFYING"
    VERIFIED = "VERIFIED"
    ACCEPTED = "ACCEPTED"
    FAILED = "FAILED"
    RECOVERY = "RECOVERY"
    REPLANNING = "REPLANNING"


ALLOWED_TRANSITIONS: dict[ExecutionStatus, set[ExecutionStatus]] = {
    ExecutionStatus.PLANNED: {ExecutionStatus.AUTHORIZED},
    ExecutionStatus.AUTHORIZED: {ExecutionStatus.EXECUTING},
    ExecutionStatus.EXECUTING: {ExecutionStatus.VERIFYING, ExecutionStatus.FAILED},
    ExecutionStatus.VERIFYING: {ExecutionStatus.VERIFIED, ExecutionStatus.FAILED},
    ExecutionStatus.VERIFIED: {ExecutionStatus.ACCEPTED, ExecutionStatus.FAILED},
    ExecutionStatus.FAILED: {ExecutionStatus.RECOVERY, ExecutionStatus.REPLANNING},
    ExecutionStatus.RECOVERY: {ExecutionStatus.EXECUTING, ExecutionStatus.REPLANNING},
    ExecutionStatus.REPLANNING: {ExecutionStatus.PLANNED},
    ExecutionStatus.ACCEPTED: set(),
}


class InvalidExecutionTransition(Exception):
    pass


class MissingExecutionEvidence(Exception):
    pass


class ExecutionRecord(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    execution_id: str

    task_id: str

    status: ExecutionStatus

    created_at: datetime

    updated_at: datetime


def create_execution(task_id: str) -> ExecutionRecord:
    now = datetime.now(UTC)

    return ExecutionRecord(
        execution_id=str(uuid4()),
        task_id=task_id,
        status=ExecutionStatus.PLANNED,
        created_at=now,
        updated_at=now,
    )


def transition_execution(
    record: ExecutionRecord,
    target: ExecutionStatus | str,
    evidence: list[EvidenceRecord] | tuple[EvidenceRecord, ...] = (),
    failure_reason: str | None = None,
) -> ExecutionRecord:
    try:
        status = ExecutionStatus(target)
    except ValueError as exc:
        raise InvalidExecutionTransition(
            f"Unknown execution status: {target!r}"
        ) from exc

    if status not in ALLOWED_TRANSITIONS[record.status]:
        raise InvalidExecutionTransition(
            f"Invalid execution transition: {record.status} -> {status}"
        )

    if status is ExecutionStatus.ACCEPTED:
        valid = [
            item
            for item in evidence
            if item.task_id == record.task_id and item.status == "PASSED"
        ]

        if not valid:
            raise MissingExecutionEvidence(
                "ACCEPTED requires passing evidence associated with this task."
            )

    if status is ExecutionStatus.FAILED and not (failure_reason or "").strip():
        raise ValueError("A failure reason is required.")

    return record.model_copy(
        update={
            "status": status,
            "updated_at": datetime.now(UTC),
        }
    )
