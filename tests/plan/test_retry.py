"""Deterministic tests for the bounded retry helper (CLAUDE-EXEC-1)."""

from __future__ import annotations

import pytest

from adf.ops.retry import bounded_retry


class RecordingSleeper:
    """Records requested delays instead of actually sleeping."""

    def __init__(self) -> None:
        self.delays: list[float] = []

    def __call__(self, delay: float) -> None:
        self.delays.append(delay)


def test_first_call_success_returns_result_without_sleeping() -> None:
    sleeper = RecordingSleeper()
    calls: list[int] = []

    def operation() -> str:
        calls.append(1)
        return "ok"

    result = bounded_retry(operation, sleeper=sleeper)

    assert result == "ok"
    assert len(calls) == 1
    assert sleeper.delays == []


def test_retry_then_success_records_exponential_delays() -> None:
    sleeper = RecordingSleeper()
    calls: list[int] = []

    def operation() -> int:
        calls.append(1)
        if len(calls) < 3:
            raise RuntimeError(f"transient failure {len(calls)}")
        return len(calls)

    result = bounded_retry(
        operation,
        attempts=3,
        base_delay=0.01,
        max_delay=1.0,
        sleeper=sleeper,
    )

    assert result == 3
    assert len(calls) == 3
    assert sleeper.delays == pytest.approx([0.01, 0.02])


def test_exhaustion_reraises_the_final_exception() -> None:
    sleeper = RecordingSleeper()
    last_failure = ValueError("last")
    failures = [
        RuntimeError("first"),
        RuntimeError("second"),
        last_failure,
    ]

    def operation() -> object:
        raise failures.pop(0)

    with pytest.raises(ValueError, match="last") as excinfo:
        bounded_retry(operation, attempts=3, sleeper=sleeper)

    assert excinfo.value is last_failure
    assert sleeper.delays == pytest.approx([0.01, 0.02])


def test_attempts_zero_is_rejected_before_any_call() -> None:
    called = False

    def operation() -> str:
        nonlocal called
        called = True
        return "never"

    with pytest.raises(ValueError):
        bounded_retry(operation, attempts=0)

    assert called is False


@pytest.mark.parametrize("attempts", [-1, -100])
def test_negative_attempts_are_rejected(attempts: int) -> None:
    with pytest.raises(ValueError):
        bounded_retry(lambda: "never", attempts=attempts)


def test_single_attempt_makes_one_call_and_never_sleeps() -> None:
    sleeper = RecordingSleeper()
    calls: list[int] = []

    def operation() -> int:
        calls.append(1)
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError, match="boom"):
        bounded_retry(operation, attempts=1, sleeper=sleeper)

    assert len(calls) == 1
    assert sleeper.delays == []


def test_delay_is_capped_at_max_delay() -> None:
    sleeper = RecordingSleeper()

    def operation() -> object:
        raise RuntimeError("always fails")

    with pytest.raises(RuntimeError, match="always fails"):
        bounded_retry(
            operation,
            attempts=5,
            base_delay=0.1,
            max_delay=0.3,
            sleeper=sleeper,
        )

    assert sleeper.delays == pytest.approx([0.1, 0.2, 0.3, 0.3])


def test_non_exception_base_classes_propagate_immediately() -> None:
    sleeper = RecordingSleeper()

    def operation() -> object:
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        bounded_retry(operation, attempts=3, sleeper=sleeper)

    assert sleeper.delays == []
