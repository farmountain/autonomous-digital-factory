"""Deterministic, injectable time source (R-CLOCK-1).

Time-bound logic (approval expiry, lease expiry, token TTL) should depend on an
injected ``Clock`` instead of the wall clock, so tests can freeze and advance
time without sleeping.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Protocol


class Clock(Protocol):
    """Minimal time source: a single ``now`` accessor."""

    def now(self) -> datetime:
        """Return the current time as a timezone-aware ``datetime``."""
        ...


class SystemClock:
    """Wall-clock time source backed by the system clock.

    ``now`` always returns a timezone-aware UTC datetime.
    """

    def now(self) -> datetime:
        """Return the current time as a timezone-aware UTC datetime."""
        return datetime.now(UTC)


class FixedClock:
    """Controllable clock for deterministic tests.

    Time is frozen at ``start`` until :meth:`advance` is called.

    Raises:
        ValueError: if ``start`` is a naive datetime.
    """

    def __init__(self, start: datetime) -> None:
        if start.tzinfo is None or start.utcoffset() is None:
            raise ValueError(
                "FixedClock rejects naive datetimes: start must be timezone-aware"
            )
        self._current: datetime = start

    def now(self) -> datetime:
        """Return the frozen time."""
        return self._current

    def advance(self, seconds: float) -> None:
        """Move the frozen time by ``seconds`` (positive or negative)."""
        self._current += timedelta(seconds=seconds)
