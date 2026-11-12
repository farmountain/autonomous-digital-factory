"""W6-S13-R1 Workstream 4: corrected cost accounting (fixes M6).

The prior S12 aggregated cost-per-accepted-task divided the pooled total by 2x each
arm's accepted tasks - a denominator bug that also mixed plan length into
acceptance. This module computes per-arm cost over VALID-run tasks only and keeps
the arithmetic-vs-billing reconciliation distinction explicit.
"""

from __future__ import annotations


def cost_per_accepted_task(arm_total_cost: float, accepted_tasks: int) -> float | None:
    if accepted_tasks <= 0:
        return None
    return arm_total_cost / accepted_tasks


def aggregate_cost_per_tasks(total_cost: float, arms: dict[str, float]) -> float:
    """Prior (invalid) pooled formula retained only for auditable comparison:
    total_cost / (n_arms * per-arm tasks). NOT a recommended figure."""
    n = len(arms)
    if n == 0 or sum(arms.values()) == 0:
        return 0.0
    return total_cost / n / sum(arms.values())


class BillingReconciliation:
    """Distinguish arithmetic reconciliation (sum of estimates) from independent
    billing reconciliation (provider usage/billing). Only the latter is verified."""

    def __init__(self) -> None:
        self.arithmetic_reconciled: bool = False
        self.billing_reconciled: bool = False
        self.note = (
            "arithmetic reconciliation re-sums the same estimates and is NOT "
            "independent; billing reconciliation requires provider usage capture."
        )

    def record_arithmetic(self, ok: bool) -> None:
        self.arithmetic_reconciled = ok

    def record_billing(self, ok: bool, basis: str) -> None:
        self.billing_reconciled = ok
        self.note = basis
