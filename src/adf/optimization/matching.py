"""Constrained assignment optimizer (W12-D2).

Hard constraints filter, then a deterministic greedy assignment respects
capacity. This is not a MILP solver; it reports itself as greedy and refuses
infeasible buyers rather than over-allocating.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from adf.optimization.state import ProviderState


@dataclass(frozen=True)
class BuyerRequest:
    buyer_id: str
    quantity: int
    budget: float
    deadline_hours: float
    needs_tracking: bool = True


@dataclass(frozen=True)
class Assignment:
    buyer_id: str
    provider_id: str
    quantity: int
    price: float


@dataclass
class AssignmentResult:
    assignments: list[Assignment] = field(default_factory=list)
    unassigned: dict[str, str] = field(default_factory=dict)
    method: str = "greedy"

    def concentration(self) -> float:
        if not self.assignments:
            return 1.0
        total = sum(item.quantity for item in self.assignments)
        shares = {}
        for item in self.assignments:
            shares[item.provider_id] = shares.get(item.provider_id, 0) + item.quantity
        return sum((quantity / total) ** 2 for quantity in shares.values())


def assign(
    requests: list[BuyerRequest], providers: list[ProviderState]
) -> AssignmentResult:
    remaining = {provider.provider_id: provider.capacity for provider in providers}
    result = AssignmentResult()
    for request in sorted(
        requests, key=lambda item: (item.deadline_hours, -item.budget)
    ):
        feasible = [
            provider
            for provider in providers
            if provider.price <= request.budget
            and provider.sla_hours <= request.deadline_hours
            and remaining[provider.provider_id] >= request.quantity
        ]
        if not feasible:
            result.unassigned[request.buyer_id] = "no feasible provider with capacity"
            continue
        chosen = max(
            feasible,
            key=lambda provider: (
                provider.reliability,
                -provider.price,
                -provider.sla_hours,
            ),
        )
        remaining[chosen.provider_id] -= request.quantity
        result.assignments.append(
            Assignment(
                request.buyer_id,
                chosen.provider_id,
                request.quantity,
                chosen.price * request.quantity,
            )
        )
    return result
