"""Bounded exponential backoff with injectable jitter and sleep."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


class Backoff:
    """Bounded exponential backoff policy with deterministic test seams.

    ``delay`` computes ``base * factor ** (attempt - 1)``, capped at
    ``max_delay``. An optional ``jitter`` callable receives the capped delay
    and its result is clamped to ``[0.0, max_delay]``.
    """

    def __init__(
        self,
        base: float = 0.1,
        factor: float = 2.0,
        max_delay: float = 5.0,
        jitter: Callable[[float], float] | None = None,
    ) -> None:
        self.base = base
        self.factor = factor
        self.max_delay = max_delay
        self.jitter = jitter

    def delay(self, attempt: int) -> float:
        """Return the delay before ``attempt`` (1-based)."""
        if attempt < 1:
            raise ValueError("attempt must be >= 1")
        value = self.base * self.factor ** (attempt - 1)
        capped = min(value, self.max_delay)
        if self.jitter is None:
            return capped
        jittered = self.jitter(capped)
        return min(max(jittered, 0.0), self.max_delay)

    def run(
        self,
        operation: Callable[[], T],
        *,
        attempts: int = 3,
        sleep: Callable[[float], None] = time.sleep,
    ) -> T:
        """Run ``operation``, retrying failures and re-raising the last error.

        Catching ``Exception`` is deliberate: this runner is the retry
        boundary. ``sleep`` is called only between failed attempts.
        """
        if attempts < 1:
            raise ValueError("attempts must be >= 1")
        for attempt in range(1, attempts + 1):
            try:
                return operation()
            except Exception:
                if attempt == attempts:
                    raise
                sleep(self.delay(attempt))
        raise AssertionError("unreachable")
