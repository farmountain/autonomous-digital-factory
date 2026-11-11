"""Bounded retry, backoff and circuit breaking (Week 5, Session 1).

All time inputs are injected so the policy is deterministic under test. No
module here calls `time.sleep`; sleeping belongs to the caller and is bounded by
`RetryBudget`.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import StrEnum


@dataclass(frozen=True)
class RetryBudget:
    """A retry budget that cannot grow without bound.

    `deadline_s` is measured from the first attempt; once it passes no further
    retry is allowed even if attempts remain.
    """

    max_attempts: int = 3
    base_delay_s: float = 0.5
    multiplier: float = 2.0
    max_delay_s: float = 30.0
    jitter_fraction: float = 0.1
    deadline_s: float = 120.0

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be at least 1.")
        if self.base_delay_s < 0 or self.max_delay_s < 0:
            raise ValueError("delays must be non-negative.")
        if self.multiplier < 1:
            raise ValueError("multiplier must be at least 1.")
        if not 0.0 <= self.jitter_fraction <= 1.0:
            raise ValueError("jitter_fraction must be within [0, 1].")
        if self.deadline_s <= 0:
            raise ValueError("deadline_s must be positive.")

    def nominal_delay(self, attempt: int) -> float:
        """Delay before retry number `attempt` (1-based), before jitter."""
        if attempt < 1:
            raise ValueError("attempt must be at least 1.")
        delay = self.base_delay_s * (self.multiplier ** (attempt - 1))
        return min(delay, self.max_delay_s)

    def delay(self, attempt: int, rng: random.Random | None = None) -> float:
        """Jittered delay, never above `max_delay_s` and never negative."""
        generator = rng or random.Random(0)
        nominal = self.nominal_delay(attempt)
        spread = nominal * self.jitter_fraction
        return max(
            0.0, min(nominal + generator.uniform(-spread, spread), self.max_delay_s)
        )

    def allows(self, attempt: int, elapsed_s: float = 0.0) -> bool:
        """True when another attempt is permitted by count and deadline."""
        return attempt < self.max_attempts and elapsed_s < self.deadline_s


class CircuitState(StrEnum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitBreaker:
    """Fail-closed breaker with a single half-open trial.

    `allow()` is a pure function of state, time and configuration; `now` is
    always supplied by the caller so behaviour is reproducible.
    """

    def __init__(
        self,
        *,
        failure_threshold: int = 3,
        cooldown_s: float = 30.0,
        name: str = "",
    ) -> None:
        if failure_threshold < 1:
            raise ValueError("failure_threshold must be at least 1.")
        if cooldown_s <= 0:
            raise ValueError("cooldown_s must be positive.")
        self.name = name
        self.failure_threshold = failure_threshold
        self.cooldown_s = cooldown_s
        self.state = CircuitState.CLOSED
        self.failures = 0
        self.opened_at: float | None = None
        self.half_open_trial = False

    def allow(self, now: float) -> bool:
        if self.state is CircuitState.CLOSED:
            return True

        if self.state is CircuitState.OPEN:
            if self.opened_at is not None and now - self.opened_at >= self.cooldown_s:
                self.state = CircuitState.HALF_OPEN
                self.half_open_trial = True  # this call is the single trial
                return True
            return False

        # HALF_OPEN: exactly one trial may pass.
        if self.half_open_trial:
            return False
        self.half_open_trial = True
        return True

    def record_success(self) -> None:
        self.state = CircuitState.CLOSED
        self.failures = 0
        self.opened_at = None
        self.half_open_trial = False

    def record_failure(self, now: float) -> None:
        if self.state is CircuitState.HALF_OPEN:
            self.state = CircuitState.OPEN
            self.opened_at = now
            self.half_open_trial = False
            return

        self.failures += 1
        if self.failures >= self.failure_threshold:
            self.state = CircuitState.OPEN
            self.opened_at = now
