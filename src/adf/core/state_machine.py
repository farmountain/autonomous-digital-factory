from dataclasses import dataclass
from datetime import UTC, datetime

from adf.models.evidence import Evidence, EvidenceResult
from adf.models.task import Task, TaskStatus


class InvalidTransitionError(Exception):
    pass


class MissingEvidenceError(Exception):
    pass


class MissingFailureReasonError(Exception):
    pass


@dataclass(frozen=True)
class Transition:
    source: TaskStatus
    target: TaskStatus


ALLOWED_TRANSITIONS = {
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


def transition_task(
    task: Task,
    target: TaskStatus,
    evidence: list[Evidence] | None = None,
    failure_reason: str | None = None,
) -> Task:

    # StrEnum members compare equal to their string values, so an untyped
    # caller can pass "PLANNED" and still satisfy the whitelist lookup.
    # model_copy() does not validate, so without this coercion the returned
    # Task would carry a plain str in status. Normalise first: the returned
    # Task must always hold a TaskStatus member.
    try:
        target = TaskStatus(target)
    except (TypeError, ValueError) as exc:
        raise InvalidTransitionError(f"Unknown target state: {target!r}") from exc

    transition = Transition(
        source=task.status,
        target=target,
    )

    if transition not in ALLOWED_TRANSITIONS:
        raise InvalidTransitionError(f"Invalid transition: {task.status} -> {target}")

    evidence = evidence or []

    if target == TaskStatus.ACCEPTED:
        valid_evidence = [
            item
            for item in evidence
            if item.subject_id == task.id and item.result == EvidenceResult.PASS
        ]

        if not valid_evidence:
            raise MissingEvidenceError(
                "Acceptance requires passing evidence associated with this task."
            )

    if target == TaskStatus.FAILED:
        if not failure_reason or not failure_reason.strip():
            raise MissingFailureReasonError("A failure reason is required.")

    # Pydantic v2 models are not dataclasses, so dataclasses.replace() cannot be
    # used here. model_copy keeps the original instance untouched.
    return task.model_copy(
        update={
            "status": target,
            "updated_at": datetime.now(UTC),
        }
    )
