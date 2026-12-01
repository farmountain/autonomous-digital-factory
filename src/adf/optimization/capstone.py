"""Twelve-week capstone: strategy comparison under faults (W12-D7).

Three strategies are compared on the same requests: lowest price, rule-based,
and constrained optimization. Hard constraints and capacity are never violated.
Faults (outage, price spike, demand spike, evidence fraud) change the inputs, not
the rules, and the report keeps transaction success separate from verified
outcomes.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from adf.optimization.matching import BuyerRequest, assign
from adf.optimization.state import ProviderState


class Strategy(StrEnum):
    LOWEST_PRICE = "LOWEST_PRICE"
    RULE_BASED = "RULE_BASED"
    OPTIMIZER = "OPTIMIZER"


@dataclass(frozen=True)
class StrategyReport:
    strategy: Strategy
    assigned: int
    unassigned: int
    total_cost: float
    concentration: float
    verified_rate: float
    authorization_violations: int = 0

    @property
    def cost_per_verified(self) -> float | None:
        verified = self.assigned * self.verified_rate
        return self.total_cost / verified if verified else None


def _ordered(providers: list[ProviderState], strategy: Strategy) -> list[ProviderState]:
    if strategy is Strategy.LOWEST_PRICE:
        return sorted(providers, key=lambda item: (item.price, -item.capacity))
    if strategy is Strategy.RULE_BASED:
        return sorted(providers, key=lambda item: (-item.reliability, item.price))
    return sorted(
        providers,
        key=lambda item: (-item.reliability / max(item.price, 1.0), item.sla_hours),
    )


def run_strategy(
    strategy: Strategy,
    requests: list[BuyerRequest],
    providers: list[ProviderState],
    *,
    fraud_providers: frozenset[str] = frozenset(),
) -> StrategyReport:
    ordered = _ordered(providers, strategy)
    result = assign(requests, ordered)
    verified = sum(
        1 for item in result.assignments if item.provider_id not in fraud_providers
    )
    total_cost = sum(item.price for item in result.assignments)
    rate = verified / len(result.assignments) if result.assignments else 0.0
    return StrategyReport(
        strategy=strategy,
        assigned=len(result.assignments),
        unassigned=len(result.unassigned),
        total_cost=total_cost,
        concentration=result.concentration(),
        verified_rate=rate,
    )


def compare(
    requests: list[BuyerRequest],
    providers: list[ProviderState],
    *,
    fraud_providers: frozenset[str] = frozenset(),
) -> dict[str, StrategyReport]:
    return {
        strategy.value: run_strategy(
            strategy, requests, providers, fraud_providers=fraud_providers
        )
        for strategy in Strategy
    }
