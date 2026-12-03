"""Deterministic clock tests for time-bound logic (PILOT-001)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import pytest

from adf.ops.clock import Clock, FixedClock, SystemClock

START = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def test_fixed_clock_returns_the_frozen_value_across_calls() -> None:
    clock = FixedClock(START)

    assert clock.now() == START
    assert clock.now() == START


def test_fixed_clock_advances_forward() -> None:
    clock = FixedClock(START)

    clock.advance(90)

    assert clock.now() == START + timedelta(seconds=90)


def test_fixed_clock_advances_backward() -> None:
    clock = FixedClock(START)

    clock.advance(-90)

    assert clock.now() == START - timedelta(seconds=90)


def test_fixed_clock_advance_accepts_fractional_seconds() -> None:
    clock = FixedClock(START)

    clock.advance(0.5)
    clock.advance(-0.25)

    assert clock.now() == START + timedelta(seconds=0.25)


def test_fixed_clock_advances_are_cumulative() -> None:
    clock = FixedClock(START)

    clock.advance(60)
    clock.advance(30)
    clock.advance(-15)

    assert clock.now() == START + timedelta(seconds=75)


@pytest.mark.parametrize(
    "naive",
    [
        datetime(2026, 1, 1, 12, 0),
        datetime(2026, 1, 1, 12, 0, 0, 123456),
    ],
)
def test_fixed_clock_rejects_naive_datetimes(naive: datetime) -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        FixedClock(naive)


def test_fixed_clock_preserves_an_aware_non_utc_instant() -> None:
    offset = timezone(timedelta(hours=2))
    start = datetime(2026, 1, 1, 12, 0, tzinfo=offset)

    clock = FixedClock(start)

    assert clock.now() == start
    assert clock.now().utcoffset() == timedelta(hours=2)


def test_system_clock_returns_timezone_aware_utc() -> None:
    value = SystemClock().now()

    assert isinstance(value, datetime)
    assert value.tzinfo is UTC
    assert value.utcoffset() == timedelta(0)


def test_system_clock_reads_the_wall_clock_as_utc() -> None:
    clock = SystemClock()
    before = datetime.now(UTC)

    value = clock.now()

    after = datetime.now(UTC)
    assert before <= value <= after


def test_both_clocks_satisfy_the_clock_protocol() -> None:
    assert isinstance(SystemClock(), Clock)
    assert isinstance(FixedClock(START), Clock)
