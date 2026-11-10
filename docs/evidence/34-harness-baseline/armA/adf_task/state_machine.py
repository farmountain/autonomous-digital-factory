"""Transition rules for the ADF task workflow."""

from __future__ import annotations

from datetime import datetime, timedelta
from types import MappingProxyType
from typing import Any, Mapping

from .models import Evidence, EvidenceResult, Task, TaskStatus, utc_now

#: Number of retries allowed after the initial attempt.
MAX_RETRIES = 3

#: Transitions accepted by :func:`transition_task`.
_ALLOWED_TRANSITIONS: Mapping[TaskStatus, frozenset[TaskStatus]] = MappingProxyType(
    {
        TaskStatus.CREATED: frozenset({TaskStatus.PLANNED, TaskStatus.CANCELLED}),
        TaskStatus.PLANNED: frozenset({TaskStatus.READY, TaskStatus.CANCELLED}),
        TaskStatus.READY: frozenset({TaskStatus.EXECUTING, TaskStatus.CANCELLED}),
        TaskStatus.EXECUTING: frozenset(
            {TaskStatus.VERIFYING, TaskStatus.FAILED, TaskStatus.CANCELLED}
        ),
        TaskStatus.VERIFYING: frozenset(
            {TaskStatus.ACCEPTED, TaskStatus.FAILED, TaskStatus.CANCELLED}
        ),
        TaskStatus.FAILED: frozenset({TaskStatus.READY, TaskStatus.CANCELLED}),
        TaskStatus.ACCEPTED: frozenset(),
        TaskStatus.CANCELLED: frozenset(),
    }
)


class InvalidTransitionError(ValueError):
    """Raised when a task cannot move to the requested status."""


def can_retry(retry_count: int) -> bool:
    """Return whether another retry is permitted.

    ``retry_count`` is the number of retries already used.  A task may be
    retried at most ``MAX_RETRIES`` times (three by default).
    """

    if isinstance(retry_count, bool) or not isinstance(retry_count, int):
        raise TypeError("retry_count must be an integer")
    if retry_count < 0:
        raise ValueError("retry_count cannot be negative")
    return retry_count < MAX_RETRIES


def _coerce_evidence(value: Evidence | Mapping[str, Any]) -> Evidence:
    if isinstance(value, Evidence):
        return value
    if isinstance(value, Mapping):
        return Evidence.model_validate(value)
    raise TypeError("evidence must be an Evidence instance")


def _next_updated_at(task: Task) -> datetime:
    """Return a UTC timestamp strictly later than the task's current one."""

    now = utc_now()
    if now <= task.updated_at:
        return task.updated_at + timedelta(microseconds=1)
    return now


def transition_task(
    task: Task,
    target: TaskStatus | str,
    evidence: Evidence | Mapping[str, Any] | None = None,
    failure_reason: str | None = None,
) -> Task:
    """Return a copy of ``task`` transitioned to ``target``.

    The original task is never mutated.  A transition to ``ACCEPTED`` needs
    passing evidence, either supplied with the call or already recorded on the
    task.  A transition to ``FAILED`` needs a failure reason or failing
    evidence.  Tasks that fail may return to ``READY`` until the retry limit is
    exhausted.
    """

    if not isinstance(task, Task):
        raise TypeError("task must be a Task instance")

    try:
        target_status = TaskStatus(target)
    except (TypeError, ValueError) as exc:
        raise InvalidTransitionError(f"unknown target status: {target!r}") from exc

    if target_status == task.status:
        raise InvalidTransitionError(
            f"task is already in status {task.status.value!r}"
        )

    allowed = _ALLOWED_TRANSITIONS[task.status]
    if target_status not in allowed:
        raise InvalidTransitionError(
            f"cannot transition task from {task.status.value!r} "
            f"to {target_status.value!r}"
        )

    new_evidence: Evidence | None = None
    if evidence is not None:
        new_evidence = _coerce_evidence(evidence)
        if new_evidence.subject_id != task.id:
            raise InvalidTransitionError(
                "evidence subject_id does not match the task id"
            )

    all_evidence = task.evidence + ((new_evidence,) if new_evidence else ())

    reason = failure_reason
    if reason is not None:
        if not isinstance(reason, str):
            raise TypeError("failure_reason must be a string or None")
        reason = reason.strip() or None

    if target_status is not TaskStatus.FAILED and failure_reason is not None:
        raise InvalidTransitionError(
            "failure_reason is only valid when transitioning to FAILED"
        )

    if target_status == TaskStatus.ACCEPTED:
        if new_evidence is not None:
            if new_evidence.result is not EvidenceResult.PASS:
                raise InvalidTransitionError(
                    "acceptance requires evidence with a PASS result"
                )
        elif not any(item.result is EvidenceResult.PASS for item in task.evidence):
            raise InvalidTransitionError(
                "acceptance requires passing evidence"
            )

    if target_status == TaskStatus.FAILED:
        if new_evidence is not None and new_evidence.result is EvidenceResult.PASS:
            raise InvalidTransitionError(
                "cannot transition to FAILED with passing evidence"
            )
        has_failing_evidence = any(
            item.result in (EvidenceResult.FAIL, EvidenceResult.ERROR)
            for item in all_evidence
        )
        if reason is None and not has_failing_evidence:
            raise InvalidTransitionError(
                "failure requires a failure_reason or failing evidence"
            )

    if (
        task.status is TaskStatus.FAILED
        and target_status is TaskStatus.READY
        and not can_retry(task.retry_count)
    ):
        raise InvalidTransitionError(
            f"retry limit of {MAX_RETRIES} retries has been reached"
        )

    updates: dict[str, Any] = {
        "status": target_status,
        "updated_at": _next_updated_at(task),
        "evidence": all_evidence,
        # failure_reason describes the current FAILED state only.
        "failure_reason": reason if target_status is TaskStatus.FAILED else None,
    }
    if task.status is TaskStatus.FAILED and target_status is TaskStatus.READY:
        updates["retry_count"] = task.retry_count + 1

    return task.model_copy(update=updates)


__all__ = ["can_retry", "transition_task"]
