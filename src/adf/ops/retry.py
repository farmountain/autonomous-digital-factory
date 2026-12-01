"""Bounded retry helper for transient operations.

Deterministic, dependency-free and provider-agnostic: callers inject both the
operation and the sleeper, so tests never wait on wall-clock time and the helper
never touches the network.
"""

from __future__ import annotations

import time
from collections.abc import Callable


def bounded_retry[T](
    operation: Callable[[], T],
    *,
    attempts: int = 3,
    base_delay: float = 0.01,
    max_delay: float = 1.0,
    sleeper: Callable[[float], None] = time.sleep,
) -> T:
    """Return ``operation()``, retrying transient failures with backoff.

    ``operation`` is called at most ``attempts`` times. After a failed attempt
    that is not the last, ``sleeper`` is called with
    ``min(base_delay * 2**n, max_delay)`` where ``n`` is the zero-based index of
    the failed attempt. When every attempt fails, the last exception is
    re-raised unchanged.

    Raises:
        ValueError: if ``attempts`` is less than 1.
    """
    if attempts < 1:
        raise ValueError(f"attempts must be at least 1, got {attempts}")

    for attempt in range(attempts):
        try:
            return operation()
        except Exception:
            if attempt + 1 >= attempts:
                raise
            sleeper(min(base_delay * 2**attempt, max_delay))

    raise AssertionError("unreachable: retry loop must return or raise")
