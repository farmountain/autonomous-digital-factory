"""Deterministic clock tests (PILOT-003, R-CLOCK-1)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from adf.ops.clock import Clock, FixedClock, SystemClock

START = datetime(2026, 1, 2, 3, 4, 5, 678901, tzinfo=UTC)


def accept(clock: Clock) -> datetime:
    """Consume any ``Clock`` implementation through its protocol only."""
    return clock.now()


def test_fixed_clock_stays_frozen_across_reads() -> None:
    clock = FixedClock(START)

    first = clock.now()
    second = clock.now()

    assert first == START
    assert second == START
    assert first == second


def test_fixed_clock_advances_forward() -> None:
    clock = FixedClock(START)

    clock.advance(90)

    assert clock.now() == START + timedelta(seconds=90)


def test_fixed_clock_advances_backward() -> None:
    clock = FixedClock(START)

    clock.advance(-90)

    assert clock.now() == START - timedelta(seconds=90)


def test_fixed_clock_advance_accumulates_and_accepts_fractions() -> None:
    clock = FixedClock(START)

    clock.advance(0.25)
    clock.advance(-1.5)

    assert clock.now() == START - timedelta(seconds=1.25)


def test_fixed_clock_preserves_utc_awareness_after_advance() -> None:
    clock = FixedClock(START)

    clock.advance(-3600)

    current = clock.now()
    assert current.tzinfo is UTC
    assert current.utcoffset() == timedelta(0)


def test_fixed_clock_rejects_naive_datetime() -> None:
    naive = datetime(2026, 1, 2, 3, 4, 5)

    with pytest.raises(ValueError, match="naive"):
        FixedClock(naive)


def test_system_clock_returns_timezone_aware_utc() -> None:
    current = SystemClock().now()

    assert current.tzinfo is UTC
    assert current.utcoffset() == timedelta(0)


def test_fixed_clock_satisfies_the_clock_protocol() -> None:
    assert accept(FixedClock(START)) == START


def test_system_clock_satisfies_the_clock_protocol() -> None:
    current = accept(SystemClock())

    assert current.utcoffset() == timedelta(0)
