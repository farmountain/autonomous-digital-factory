"""Recovery metrics: what happened after a failure, in countable terms.

These are operational counters, not business evidence. They answer "do we
recover, how often, and do we ever duplicate an effect while doing it".
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class RecoveryMetrics:
    attempts: int = 0
    recovered: int = 0
    unresolved: int = 0
    escalated: int = 0
    duplicate_effects_blocked: int = 0
    _by_class: dict[str, int] = field(default_factory=dict)

    def record_attempt(self, failure_class: str = "") -> None:
        self.attempts += 1
        if failure_class:
            self._by_class[failure_class] = self._by_class.get(failure_class, 0) + 1

    def record_recovered(self) -> None:
        self.recovered += 1

    def record_unresolved(self) -> None:
        self.unresolved += 1

    def record_escalated(self) -> None:
        self.escalated += 1

    def record_duplicate_blocked(self) -> None:
        self.duplicate_effects_blocked += 1

    @property
    def recovery_rate(self) -> float | None:
        if self.attempts == 0:
            return None
        return self.recovered / self.attempts

    @property
    def unresolved_rate(self) -> float | None:
        if self.attempts == 0:
            return None
        return self.unresolved / self.attempts

    def snapshot(self) -> dict:
        return {
            "attempts": self.attempts,
            "recovered": self.recovered,
            "unresolved": self.unresolved,
            "escalated": self.escalated,
            "duplicate_effects_blocked": self.duplicate_effects_blocked,
            "recovery_rate": self.recovery_rate,
            "unresolved_rate": self.unresolved_rate,
            "by_failure_class": dict(sorted(self._by_class.items())),
        }
