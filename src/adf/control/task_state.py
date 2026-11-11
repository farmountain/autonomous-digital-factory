"""Task execution states (W4-V3).

    PLANNED -> STARTED -> EFFECT_CONFIRMED -> VERIFIED
                   |              ^
                   v              |
             OUTCOME_UNKNOWN -> RECONCILIATION_REQUIRED
    any -> FAILED

A STARTED task is never success. After a restart, a task whose effect may have
landed is OUTCOME_UNKNOWN until reconciliation proves it.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class TaskState(StrEnum):
    PLANNED = "PLANNED"
    STARTED = "STARTED"
    EFFECT_CONFIRMED = "EFFECT_CONFIRMED"
    VERIFIED = "VERIFIED"
    OUTCOME_UNKNOWN = "OUTCOME_UNKNOWN"
    RECONCILIATION_REQUIRED = "RECONCILIATION_REQUIRED"
    FAILED = "FAILED"


ALLOWED = {
    TaskState.PLANNED: {TaskState.STARTED, TaskState.FAILED},
    TaskState.STARTED: {
        TaskState.EFFECT_CONFIRMED,
        TaskState.OUTCOME_UNKNOWN,
        TaskState.FAILED,
    },
    TaskState.OUTCOME_UNKNOWN: {
        TaskState.RECONCILIATION_REQUIRED,
        TaskState.EFFECT_CONFIRMED,
        TaskState.FAILED,
    },
    TaskState.RECONCILIATION_REQUIRED: {
        TaskState.EFFECT_CONFIRMED,
        TaskState.FAILED,
    },
    TaskState.EFFECT_CONFIRMED: {TaskState.VERIFIED, TaskState.FAILED},
    TaskState.VERIFIED: set(),
    TaskState.FAILED: set(),
}


class IllegalTaskTransition(Exception):
    pass


class TaskExecution(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    task_id: str
    state: TaskState = TaskState.PLANNED
    steps_applied: int = 0
    steps_total: int = 1

    def move(self, target: TaskState) -> TaskExecution:
        if target not in ALLOWED[self.state]:
            raise IllegalTaskTransition(
                f"{self.task_id}: {self.state} -> {target} is not allowed."
            )
        return self.model_copy(update={"state": target})
