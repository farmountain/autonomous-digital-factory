"""The closed-whitelist task state machine."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime
from types import MappingProxyType
from uuid import UUID

from .errors import (
    InvalidTransitionError,
    MissingEvidenceError,
    MissingFailureReasonError,
)
from .models import Evidence, EvidenceResult, Task, TaskStatus

MAX_RETRIES = 3

#: The complete, closed whitelist of allowed transitions. States absent as keys
#: (ACCEPTED, CANCELLED) are terminal.
ALLOWED_TRANSITIONS = MappingProxyType(
    {
        TaskStatus.CREATED: frozenset({TaskStatus.PLANNED, TaskStatus.CANCELLED}),
        TaskStatus.PLANNED: frozenset({TaskStatus.READY, TaskStatus.CANCELLED}),
        TaskStatus.READY: frozenset({TaskStatus.EXECUTING, TaskStatus.CANCELLED}),
        TaskStatus.EXECUTING: frozenset({TaskStatus.VERIFYING, TaskStatus.FAILED}),
        TaskStatus.VERIFYING: frozenset({TaskStatus.ACCEPTED, TaskStatus.FAILED}),
        TaskStatus.FAILED: frozenset({TaskStatus.READY}),
        TaskStatus.ACCEPTED: frozenset(),
        TaskStatus.CANCELLED: frozenset(),
    }
)


def _coerce_status(value: object) -> TaskStatus:
    """Return *value* as a TaskStatus or raise InvalidTransitionError."""
    if isinstance(value, TaskStatus):
        return value
    if isinstance(value, str):
        try:
            return TaskStatus(value)
        except ValueError as exc:
            raise InvalidTransitionError(f"Unknown task status: {value!r}") from exc
    raise InvalidTransitionError(f"Unknown task status: {value!r}")


def _normalise_evidence(
    evidence: Evidence | Iterable[Evidence] | None,
) -> tuple[object, ...]:
    """Accept None, a single Evidence, or an iterable of evidence."""
    if evidence is None:
        return ()
    if isinstance(evidence, Evidence):
        return (evidence,)
    if isinstance(evidence, (str, bytes)):
        raise MissingEvidenceError("Evidence must be an Evidence instance or iterable")
    return tuple(evidence)


def _is_passing_evidence_for(task_id: UUID, item: object) -> bool:
    """True when *item* is a PASS result whose subject is *task_id*."""
    subject_id = getattr(item, "subject_id", None)
    result = getattr(item, "result", None)
    return subject_id == task_id and result == EvidenceResult.PASS


def can_retry(n: int) -> bool:
    """Return True only for retry counts 0, 1, and 2."""
    return isinstance(n, int) and 0 <= n < MAX_RETRIES


def transition_task(
    task: Task,
    target: TaskStatus | str,
    evidence: Evidence | Iterable[Evidence] | None = None,
    failure_reason: str | None = None,
) -> Task:
    """Return a new Task moved to *target*, or raise without mutating *task*.

    ``target`` may be a :class:`TaskStatus` member or its string value. Unknown
    values raise :class:`InvalidTransitionError`. Transitions not present in the
    closed whitelist raise :class:`InvalidTransitionError`.
    """
    current = _coerce_status(task.status)
    target_status = _coerce_status(target)

    if target_status not in ALLOWED_TRANSITIONS.get(current, frozenset()):
        raise InvalidTransitionError(
            f"Cannot transition task {task.id} from {current.value} "
            f"to {target_status.value}"
        )

    if target_status is TaskStatus.ACCEPTED:
        evidence_items = _normalise_evidence(evidence)
        if not any(
            _is_passing_evidence_for(task.id, item) for item in evidence_items
        ):
            raise MissingEvidenceError(
                f"Task {task.id} cannot be ACCEPTED without at least one "
                "PASS evidence whose subject_id matches the task"
            )

    if target_status is TaskStatus.FAILED:
        if not isinstance(failure_reason, str) or not failure_reason.strip():
            raise MissingFailureReasonError(
                f"Task {task.id} cannot be marked FAILED without a "
                "non-blank failure_reason"
            )

    return task.model_copy(
        update={
            "status": target_status,
            "updated_at": datetime.now(UTC),
        }
    )
