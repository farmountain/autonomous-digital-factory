"""Deterministic crash injection (W4-V3).

A crash point is a named position in the executor. Injecting a crash raises
`InjectedCrash`; the checkpoint stays where it was, so restarting the graph with
the same thread id re-enters the node from the previous checkpoint.

Points: before_task, before_effect, after_effect_before_ledger,
after_ledger_before_checkpoint, between_tasks, during_multi_step,
before_final_verify, during_recovery.
"""

from __future__ import annotations

CRASH_POINTS = (
    "before_task",
    "before_effect",
    "after_effect_before_ledger",
    "after_ledger_before_checkpoint",
    "between_tasks",
    "during_multi_step",
    "before_final_verify",
    "during_recovery",
)


class InjectedCrash(RuntimeError):
    def __init__(self, point: str, task_id: str | None = None) -> None:
        super().__init__(f"Injected crash at {point} ({task_id})")
        self.point = point
        self.task_id = task_id


class CrashPlan:
    def __init__(
        self, at: str | None = None, task_id: str | None = None, once: bool = True
    ) -> None:
        if at is not None and at not in CRASH_POINTS:
            raise ValueError(f"Unknown crash point: {at}")
        self.at = at
        self.task_id = task_id
        self.once = once
        self.fired = False

    def hit(self, point: str, task_id: str | None = None) -> None:
        if self.at is None or self.fired and self.once:
            return
        if point != self.at:
            return
        if self.task_id is not None and task_id != self.task_id:
            return

        self.fired = True
        raise InjectedCrash(point, task_id)
