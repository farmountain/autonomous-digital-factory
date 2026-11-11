"""Cancellation and deadline primitives (Week 5, Session 1).

Cancellation is cooperative and sticky: once cancelled, a token stays cancelled
and keeps the reason. A cancelled run must never be reported as a failed or a
completed business outcome.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field


class CancelledError(RuntimeError):
    """Raised when work continues past cancellation."""


@dataclass
class CancellationToken:
    _event: threading.Event = field(default_factory=threading.Event, repr=False)
    _reason: str = ""

    def cancel(self, reason: str = "") -> None:
        if not self._event.is_set():
            self._reason = reason
        self._event.set()

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    @property
    def reason(self) -> str:
        return self._reason

    def raise_if_cancelled(self) -> None:
        if self.cancelled:
            raise CancelledError(self._reason or "cancelled")


@dataclass(frozen=True)
class Deadline:
    """A wall-clock deadline expressed in the caller's clock domain."""

    expires_at: float

    def remaining(self, now: float) -> float:
        return max(0.0, self.expires_at - now)

    def expired(self, now: float) -> bool:
        return now >= self.expires_at

    def check(self, now: float) -> None:
        if self.expired(now):
            raise TimeoutError("deadline exceeded")
