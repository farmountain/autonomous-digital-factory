"""Error budgets and the documented exhaustion policy.

Budget arithmetic is deliberately simple and derived from a measured SLO: the
policy decision is what matters, and it must be explicit rather than inferred by
whoever reads the dashboard.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from adf.reliability.slo import SLO, Measurement


class ExhaustionAction(StrEnum):
    ALERT_ONLY = "ALERT_ONLY"
    BLOCK_NEW_WORKFLOWS = "BLOCK_NEW_WORKFLOWS"
    FREEZE_RELEASES = "FREEZE_RELEASES"
    DEGRADE = "DEGRADE"


@dataclass(frozen=True)
class ErrorBudget:
    slo: SLO

    def allowed_bad(self, measurement: Measurement) -> float:
        return (1.0 - self.slo.target) * measurement.eligible

    def consumed(self, measurement: Measurement) -> float:
        return float(measurement.eligible - measurement.good)

    def remaining(self, measurement: Measurement) -> float:
        return self.allowed_bad(measurement) - float(
            measurement.eligible - measurement.good
        )

    def exhausted(self, measurement: Measurement) -> bool:
        """Exhausted at exactly zero remaining, and with no eligible data the
        budget is *unknown*, which is treated as exhausted by callers."""

        if measurement.eligible == 0:
            return True
        return self.remaining(measurement) <= 0.0

    def burn_rate(self, measurement: Measurement) -> float | None:
        """Bad-event rate divided by the rate the target allows."""

        if measurement.eligible == 0:
            return None
        bad_ratio = (measurement.eligible - measurement.good) / measurement.eligible
        allowance = 1.0 - self.slo.target
        if allowance <= 0:
            return None
        return bad_ratio / allowance


@dataclass(frozen=True)
class BudgetPolicy:
    on_exhaustion: ExhaustionAction = ExhaustionAction.FREEZE_RELEASES
    warn_burn_rate: float = 0.5
    critical_burn_rate: float = 1.0

    def __post_init__(self) -> None:
        if self.warn_burn_rate <= 0 or self.critical_burn_rate <= 0:
            raise ValueError("burn-rate thresholds must be positive.")
        if self.critical_burn_rate < self.warn_burn_rate:
            raise ValueError("critical threshold cannot be below warn threshold.")

    def decide(self, budget: ErrorBudget, measurement: Measurement) -> dict:
        burn = budget.burn_rate(measurement)
        exhausted = budget.exhausted(measurement)
        severity = (
            "CRITICAL"
            if exhausted or (burn or 0) >= self.critical_burn_rate
            else ("WARNING" if (burn or 0) >= self.warn_burn_rate else "OK")
        )
        return {
            "exhausted": exhausted,
            "burn_rate": burn,
            "severity": severity,
            "action": self.on_exhaustion.value if exhausted else "NONE",
            "blocks_new_work": exhausted
            and self.on_exhaustion
            in {ExhaustionAction.BLOCK_NEW_WORKFLOWS, ExhaustionAction.FREEZE_RELEASES},
        }
