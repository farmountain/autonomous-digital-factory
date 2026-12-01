"""W11-D4 — hard-constraint selection, Pareto frontier, negotiation state."""

from __future__ import annotations

import pytest

from adf.network.negotiation import (
    Negotiation,
    NegotiationState,
    Requirements,
    ServiceOffer,
    is_feasible,
    pareto_frontier,
    select,
)


def offer(offer_id: str, price: float, hours: float, **overrides) -> ServiceOffer:
    base = dict(
        offer_id=offer_id,
        provider_id=f"p-{offer_id}",
        capability_id="BOOK_SHIPMENT",
        price=price,
        delivery_hours=hours,
        supports_fragile=True,
        supports_tracking=True,
        trust_verified=True,
    )
    base.update(overrides)
    return ServiceOffer(**base)


def requirements(**overrides) -> Requirements:
    base = dict(
        capability_id="BOOK_SHIPMENT",
        budget=130.0,
        deadline_hours=36.0,
        needs_fragile=True,
        needs_tracking=True,
    )
    base.update(overrides)
    return Requirements(**base)


def test_cheapest_but_infeasible_offer_is_excluded():
    offers = [
        offer("cheap", 90.0, 48.0),
        offer("fast", 120.0, 24.0),
    ]
    assert is_feasible(offers[0], requirements()) is False
    assert select(offers, requirements()).offer_id == "fast"


def test_weights_cannot_override_hard_constraints():
    offers = [offer("over-budget", 500.0, 1.0)]
    with pytest.raises(ValueError, match="no feasible"):
        select(offers, requirements(), weights={"price": 0.0, "time": 1.0})


def test_pareto_frontier_drops_dominated_offers():
    offers = [
        offer("a", 120.0, 24.0),
        offer("b", 130.0, 24.0),
        offer("c", 110.0, 30.0),
    ]
    assert [item.offer_id for item in pareto_frontier(offers)] == ["a", "c"]


def test_negotiation_reaches_execution_only_with_authorization():
    negotiation = Negotiation()
    for target in (
        NegotiationState.QUOTE_REQUESTED,
        NegotiationState.QUOTE_RECEIVED,
        NegotiationState.CANDIDATE_SELECTED,
        NegotiationState.CONTRACT_PROPOSED,
        NegotiationState.CONTRACT_ACCEPTED,
    ):
        negotiation.advance(target)
    with pytest.raises(PermissionError, match="authorization"):
        negotiation.advance(NegotiationState.EXECUTION_AUTHORIZED)
    negotiation.advance(
        NegotiationState.EXECUTION_AUTHORIZED, authorization_ref="auth-1"
    )
    assert negotiation.state is NegotiationState.EXECUTION_AUTHORIZED


def test_negative_illegal_transition_and_unverified_trust_are_rejected():
    with pytest.raises(ValueError, match="illegal"):
        Negotiation().advance(NegotiationState.CONTRACT_ACCEPTED)
    assert (
        is_feasible(offer("x", 100.0, 10.0, trust_verified=False), requirements())
        is False
    )
