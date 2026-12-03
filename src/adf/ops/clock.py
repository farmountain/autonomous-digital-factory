"""Injectable clocks for time-bound logic.

Time-dependent behaviour (approval expiry, lease expiry, token TTL) depends on
the ``Clock`` protocol rather than the wall clock, so tests can freeze and
advance time without sleeping. No global state, no network, no dependencies
beyond the standard library.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Protocol, runtime_checkable


@runtime_checkable
class Clock(Protocol):
    """Source of the current time."""

    def now(self) -> datetime:
        """Return the current time as a timezone-aware ``datetime``."""
        ...


class SystemClock:
    """Clock backed by the system wall clock, always timezone-aware UTC."""

    def now(self) -> datetime:
        """Return the current instant as a timezone-aware UTC ``datetime``."""
        return datetime.now(UTC)


class FixedClock:
    """Clock frozen at a caller-supplied instant, advanced explicitly.

    Raises:
        ValueError: if ``start`` is a naive ``datetime``.
    """

    def __init__(self, start: datetime) -> None:
        if start.tzinfo is None or start.utcoffset() is None:
            raise ValueError(
                "FixedClock requires a timezone-aware datetime, "
                f"got naive value {start!r}"
            )
        self._now = start

    def now(self) -> datetime:
        """Return the frozen instant, unchanged until ``advance`` is called."""
        return self._now

    def advance(self, seconds: float) -> None:
        """Move the frozen instant by ``seconds`` (positive or negative)."""
        self._now += timedelta(seconds=seconds)
