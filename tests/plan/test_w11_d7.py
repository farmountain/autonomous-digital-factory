"""W11-D7 — verified logistics network capstone."""

from __future__ import annotations

import pytest

from adf.network.commerce import Budget, BudgetExceeded, ExecutionGateway
from adf.network.logistics import run
from adf.network.models import AgentIdentity, Delegation
from adf.network.negotiation import Requirements, ServiceOffer
from adf.network.settlement import SettlementStatus

NOW = 1000.0
BUYER = AgentIdentity("buyer-agent", "buyer-org", verified=True)
SELLER = AgentIdentity("seller-agent", "seller-org", verified=True)


def offers() -> list[ServiceOffer]:
    return [
        ServiceOffer("cheap", "p-cheap", "BOOK_SHIPMENT", 90.0, 48.0, True, True, True),
        ServiceOffer("fast", "p-fast", "BOOK_SHIPMENT", 120.0, 24.0, True, True, True),
    ]


def delegation(**overrides) -> Delegation:
    base = dict(
        delegation_id="d1",
        principal_org="buyer-org",
        agent_id="buyer-agent",
        allowed_capabilities=("BOOK_SHIPMENT",),
        max_amount=500.0,
        expires_at=2000.0,
    )
    base.update(overrides)
    return Delegation(**base)


def requirements() -> Requirements:
    return Requirements(
        "BOOK_SHIPMENT",
        budget=130.0,
        deadline_hours=36.0,
        needs_fragile=True,
        needs_tracking=True,
    )


def test_network_selects_feasible_provider_and_settles_after_verification():
    result = run(
        offers(),
        requirements(),
        delegation=delegation(),
        buyer_agent=BUYER,
        seller_agent=SELLER,
        budget=Budget(300.0),
        gateway=ExecutionGateway(),
        now=NOW,
        verify_delivery=lambda provider: provider == "p-fast",
        buyer_idempotency_key="b1",
    )
    assert result.selected == "fast"
    assert result.booked and result.verified
    assert result.settlement is SettlementStatus.ELIGIBLE


def test_provider_claim_without_verification_blocks_settlement():
    result = run(
        offers(),
        requirements(),
        delegation=delegation(),
        buyer_agent=BUYER,
        seller_agent=SELLER,
        budget=Budget(300.0),
        gateway=ExecutionGateway(),
        now=NOW,
        verify_delivery=lambda provider: False,
        buyer_idempotency_key="b1",
    )
    assert result.booked is True
    assert result.verified is False
    assert result.settlement is SettlementStatus.NOT_ELIGIBLE


def test_duplicate_run_books_once_and_respects_budget():
    budget = Budget(150.0)
    gateway = ExecutionGateway()
    kwargs = dict(
        offers=offers(),
        requirements=requirements(),
        delegation=delegation(),
        buyer_agent=BUYER,
        seller_agent=SELLER,
        budget=budget,
        gateway=gateway,
        now=NOW,
        verify_delivery=lambda provider: True,
        buyer_idempotency_key="b1",
    )
    run(**kwargs)
    run(**kwargs)
    assert budget.committed == 120.0
    assert len([e for e in gateway.events if e.event_type == "BOOKING_CONFIRMED"]) == 1


def test_negative_over_budget_or_expired_delegation_is_refused():
    with pytest.raises(BudgetExceeded):
        run(
            offers(),
            requirements(),
            delegation=delegation(),
            buyer_agent=BUYER,
            seller_agent=SELLER,
            budget=Budget(100.0),
            gateway=ExecutionGateway(),
            now=NOW,
            verify_delivery=lambda provider: True,
            buyer_idempotency_key="b1",
        )

    expired = run(
        offers(),
        requirements(),
        delegation=delegation(expires_at=500.0),
        buyer_agent=BUYER,
        seller_agent=SELLER,
        budget=Budget(300.0),
        gateway=ExecutionGateway(),
        now=NOW,
        verify_delivery=lambda provider: True,
        buyer_idempotency_key="b1",
    )
    assert expired.booked is False
    assert "delegation expired" in expired.reasons
