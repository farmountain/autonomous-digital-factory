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


def cost_pooled_prior(
    total_cost: float, n_arms: int, arm_accepted_tasks: int
) -> float | None:
    """Prior (invalidated) pooled formula, retained for auditable comparison only:
    pooled total divided by n_arms then by that arm's accepted tasks. FIXED divisor
    (R2): previously the code divided by one arm instead of n_arms, producing
    $0.020195/$0.015427 rather than the correct $0.010098/$0.007713."""
    if n_arms <= 0 or arm_accepted_tasks <= 0:
        return None
    return total_cost / n_arms / arm_accepted_tasks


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
