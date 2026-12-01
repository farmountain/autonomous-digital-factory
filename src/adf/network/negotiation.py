"""Service negotiation and selection under hard constraints (W11-D4).

Hard constraints (budget, deadline, capability, tracking, trust) filter first;
only feasible offers are scored. Weights are a business decision and cannot
rescue an infeasible provider.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class NegotiationState(StrEnum):
    DISCOVERED = "DISCOVERED"
    QUOTE_REQUESTED = "QUOTE_REQUESTED"
    QUOTE_RECEIVED = "QUOTE_RECEIVED"
    CANDIDATE_SELECTED = "CANDIDATE_SELECTED"
    CONTRACT_PROPOSED = "CONTRACT_PROPOSED"
    CONTRACT_ACCEPTED = "CONTRACT_ACCEPTED"
    EXECUTION_AUTHORIZED = "EXECUTION_AUTHORIZED"


ALLOWED = {
    NegotiationState.DISCOVERED: {NegotiationState.QUOTE_REQUESTED},
    NegotiationState.QUOTE_REQUESTED: {NegotiationState.QUOTE_RECEIVED},
    NegotiationState.QUOTE_RECEIVED: {NegotiationState.CANDIDATE_SELECTED},
    NegotiationState.CANDIDATE_SELECTED: {NegotiationState.CONTRACT_PROPOSED},
    NegotiationState.CONTRACT_PROPOSED: {NegotiationState.CONTRACT_ACCEPTED},
    NegotiationState.CONTRACT_ACCEPTED: {NegotiationState.EXECUTION_AUTHORIZED},
    NegotiationState.EXECUTION_AUTHORIZED: set(),
}


@dataclass(frozen=True)
class ServiceOffer:
    offer_id: str
    provider_id: str
    capability_id: str
    price: float
    delivery_hours: float
    supports_fragile: bool
    supports_tracking: bool
    trust_verified: bool


@dataclass(frozen=True)
class Requirements:
    capability_id: str
    budget: float
    deadline_hours: float
    needs_fragile: bool
    needs_tracking: bool


def is_feasible(offer: ServiceOffer, requirements: Requirements) -> bool:
    return all(
        (
            offer.capability_id == requirements.capability_id,
            offer.price <= requirements.budget,
            offer.delivery_hours <= requirements.deadline_hours,
            not requirements.needs_fragile or offer.supports_fragile,
            not requirements.needs_tracking or offer.supports_tracking,
            offer.trust_verified,
        )
    )


def select(
    offers: list[ServiceOffer],
    requirements: Requirements,
    *,
    weights: dict[str, float] | None = None,
) -> ServiceOffer:
    feasible = [offer for offer in offers if is_feasible(offer, requirements)]
    if not feasible:
        raise ValueError("no feasible provider satisfies the hard constraints")
    weights = weights or {"price": 0.5, "time": 0.5}
    max_price = max(offer.price for offer in feasible) or 1.0
    max_time = max(offer.delivery_hours for offer in feasible) or 1.0

    def score(offer: ServiceOffer) -> float:
        return -(
            weights["price"] * (offer.price / max_price)
            + weights["time"] * (offer.delivery_hours / max_time)
        )

    return max(feasible, key=lambda offer: (score(offer), offer.offer_id))


def pareto_frontier(offers: list[ServiceOffer]) -> tuple[ServiceOffer, ...]:
    def dominated(candidate: ServiceOffer, other: ServiceOffer) -> bool:
        no_worse = (
            other.price <= candidate.price
            and other.delivery_hours <= candidate.delivery_hours
        )
        strictly_better = (
            other.price < candidate.price
            or other.delivery_hours < candidate.delivery_hours
        )
        return no_worse and strictly_better

    frontier = [
        offer
        for offer in offers
        if not any(dominated(offer, other) for other in offers if other is not offer)
    ]
    return tuple(sorted(frontier, key=lambda offer: offer.offer_id))


@dataclass
class Negotiation:
    state: NegotiationState = NegotiationState.DISCOVERED

    def advance(self, target: NegotiationState, *, authorization_ref: str = "") -> None:
        if target not in ALLOWED[self.state]:
            raise ValueError(f"illegal negotiation transition {self.state} -> {target}")
        if target is NegotiationState.EXECUTION_AUTHORIZED and not authorization_ref:
            raise PermissionError("execution requires an authorization reference")
        self.state = target
