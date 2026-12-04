"""Tests for the bounded exponential backoff policy (R-BACKOFF-1)."""

import pytest

from adf.ops.backoff import Backoff


def test_delay_schedule_is_exponential() -> None:
    backoff = Backoff(base=0.1, factor=2.0, max_delay=5.0)

    assert backoff.delay(1) == pytest.approx(0.1)
    assert backoff.delay(2) == pytest.approx(0.2)
    assert backoff.delay(3) == pytest.approx(0.4)


def test_delay_is_capped_at_max_delay() -> None:
    backoff = Backoff(base=1.0, factor=10.0, max_delay=5.0)

    assert backoff.delay(1) == pytest.approx(1.0)
    assert backoff.delay(2) == pytest.approx(5.0)
    assert backoff.delay(3) == pytest.approx(5.0)


def test_delay_rejects_attempt_below_one() -> None:
    backoff = Backoff()

    with pytest.raises(ValueError):
        backoff.delay(0)

    with pytest.raises(ValueError):
        backoff.delay(-1)


def test_jitter_receives_capped_delay_and_is_clamped_high() -> None:
    seen: list[float] = []

    def jitter(delay: float) -> float:
        seen.append(delay)
        return 100.0

    backoff = Backoff(base=10.0, factor=2.0, max_delay=5.0, jitter=jitter)

    assert backoff.delay(1) == pytest.approx(5.0)
    assert seen == [pytest.approx(5.0)]


def test_jitter_is_clamped_low_to_zero() -> None:
    backoff = Backoff(base=1.0, max_delay=5.0, jitter=lambda _delay: -3.0)

    assert backoff.delay(1) == pytest.approx(0.0)


def test_jitter_is_not_applied_when_absent() -> None:
    backoff = Backoff(base=0.5, factor=2.0, max_delay=5.0)

    assert backoff.delay(2) == pytest.approx(1.0)


def test_run_returns_result_without_sleeping_on_success() -> None:
    sleeps: list[float] = []
    backoff = Backoff()

    assert backoff.run(lambda: 42, sleep=sleeps.append) == 42
    assert sleeps == []


def test_run_retries_until_success() -> None:
    sleeps: list[float] = []
    calls: list[int] = []

    def operation() -> str:
        calls.append(1)
        if len(calls) < 3:
            raise RuntimeError("transient")
        return "ok"

    result = Backoff(base=0.1).run(operation, attempts=3, sleep=sleeps.append)

    assert result == "ok"
    assert len(calls) == 3
    assert sleeps == pytest.approx([0.1, 0.2])


def test_run_does_not_sleep_after_last_attempt() -> None:
    sleeps: list[float] = []
    calls: list[int] = []

    def operation() -> None:
        calls.append(1)
        raise RuntimeError("always")

    with pytest.raises(RuntimeError):
        Backoff().run(operation, attempts=2, sleep=sleeps.append)

    assert len(calls) == 2
    assert sleeps == pytest.approx([0.1])


def test_run_single_attempt_failure_does_not_sleep() -> None:
    sleeps: list[float] = []
    error = RuntimeError("only")

    def operation() -> None:
        raise error

    with pytest.raises(RuntimeError) as excinfo:
        Backoff().run(operation, attempts=1, sleep=sleeps.append)

    assert excinfo.value is error
    assert sleeps == []


def test_run_reraises_last_exception_unchanged() -> None:
    sleeps: list[float] = []
    errors = [RuntimeError("first"), RuntimeError("second"), RuntimeError("third")]
    pending = iter(errors)

    def operation() -> None:
        raise next(pending)

    with pytest.raises(RuntimeError) as excinfo:
        Backoff().run(operation, attempts=3, sleep=sleeps.append)

    assert excinfo.value is errors[-1]
    assert sleeps == pytest.approx([0.1, 0.2])


def test_run_rejects_attempts_below_one() -> None:
    backoff = Backoff()

    with pytest.raises(ValueError):
        backoff.run(lambda: 1, attempts=0)

    with pytest.raises(ValueError):
        backoff.run(lambda: 1, attempts=-1)
