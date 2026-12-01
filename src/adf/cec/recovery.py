"""Bounded ReAct recovery loop (W13-L8).

Attempts and repairs are budgeted by the controller. A failed verification counts
as a failure; exceeding the budget escalates to HUMAN_REVIEW instead of looping.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum


class RecoveryStatus(StrEnum):
    SUCCEEDED = "SUCCEEDED"
    HUMAN_REVIEW = "HUMAN_REVIEW"


@dataclass
class RecoveryLoop:
    max_attempts: int = 3
    max_repairs: int = 3
    history: list[str] = field(default_factory=list)
    state: dict = field(default_factory=dict)

    def run(
        self, action: Callable[[], bool], *, verify: Callable[[], bool]
    ) -> RecoveryStatus:
        if self.max_attempts < 1 or self.max_repairs < 0:
            raise ValueError("invalid recovery budget")
        repairs = 0
        for attempt in range(1, self.max_attempts + 1):
            self.state["attempt"] = attempt
            ok = action()
            self.history.append(f"attempt:{attempt}:{'ok' if ok else 'fail'}")
            if ok and verify():
                self.history.append("verified")
                return RecoveryStatus.SUCCEEDED
            if repairs >= self.max_repairs:
                break
            repairs += 1
            self.history.append("repair")
        self.history.append("escalated")
        return RecoveryStatus.HUMAN_REVIEW
