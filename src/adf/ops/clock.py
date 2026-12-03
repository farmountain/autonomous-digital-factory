"""Injectable clock for deterministic, time-bound behaviour.

Time-dependent components accept a :class:`Clock` instead of calling the wall
clock directly, so tests can freeze and advance time without sleeping.

This module is pure: it performs no I/O beyond reading the system clock and
holds no global state.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Protocol


class Clock(Protocol):
    """Minimal clock interface used by time-bound components."""

    def now(self) -> datetime:
        """Return the current time as a timezone-aware datetime."""
        ...


class SystemClock:
    """Clock backed by the wall clock, always timezone-aware UTC."""

    def now(self) -> datetime:
        """Return the current time as a timezone-aware UTC datetime."""
        return datetime.now(UTC)


class FixedClock:
    """Manually controlled clock for tests.

    The clock starts frozen at ``start`` and only moves when :meth:`advance` is
    called, so tests never depend on, or wait for, real time.

    Raises:
        ValueError: if ``start`` is naive (has no timezone).
    """

    def __init__(self, start: datetime) -> None:
        if start.tzinfo is None or start.utcoffset() is None:
            raise ValueError("FixedClock start must be timezone-aware, not naive")
        self._now = start

    def now(self) -> datetime:
        """Return the frozen time, unchanged since construction or last advance."""
        return self._now

    def advance(self, seconds: float) -> None:
        """Move the frozen time by ``seconds``; negative values move backwards."""
        self._now = self._now + timedelta(seconds=seconds)
