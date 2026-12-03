"""Deterministic tests for the injectable clock (PILOT-002, R-CLOCK-1)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from adf.ops.clock import FixedClock, SystemClock


def test_system_clock_returns_timezone_aware_utc() -> None:
    now = SystemClock().now()

    assert now.tzinfo is not None
    assert now.utcoffset() == timedelta(0)


def test_fixed_clock_is_frozen_until_advanced() -> None:
    start = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    clock = FixedClock(start)

    assert clock.now() == start
    assert clock.now() == start


def test_advance_moves_forward_by_fractional_seconds() -> None:
    start = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    clock = FixedClock(start)

    clock.advance(90.5)

    assert clock.now() == start + timedelta(seconds=90.5)


def test_advance_moves_backward_with_negative_seconds() -> None:
    start = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    clock = FixedClock(start)

    clock.advance(-30)

    assert clock.now() == start - timedelta(seconds=30)


def test_fixed_clock_rejects_naive_start() -> None:
    with pytest.raises(ValueError, match="naive"):
        FixedClock(datetime(2026, 1, 1, 12, 0))
