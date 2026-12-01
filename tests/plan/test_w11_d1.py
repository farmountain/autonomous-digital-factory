"""W11-D1 — agentic economy invariants and legal state transitions."""

from __future__ import annotations

import pytest

from adf.network.models import (
    AgentIdentity,
    CommerceState,
    Delegation,
    Transaction,
    advance,
    check_invariants,
)

NOW = 1000.0


def buyer() -> AgentIdentity:
    return AgentIdentity("buyer-agent", "buyer-org", verified=True)


def seller() -> AgentIdentity:
    return AgentIdentity("seller-agent", "seller-org", verified=True)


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


def tx(**overrides) -> Transaction:
    base = dict(
        transaction_id="t1",
        buyer_org="buyer-org",
        provider_org="seller-org",
        capability_id="BOOK_SHIPMENT",
        amount=120.0,
        contract_ref="contract-1",
        verification_evidence="delivery:1",
        settlement_ref="settle-1",
    )
    base.update(overrides)
    return Transaction(**base)


def test_happy_path_has_no_violations_and_advances():
    item = tx()
    assert (
        check_invariants(
            item,
            buyer_agent=buyer(),
            seller_agent=seller(),
            delegation=delegation(),
            now=NOW,
        )
        == ()
    )
    for target in (
        CommerceState.QUOTED,
        CommerceState.CONTRACTED,
        CommerceState.BOOKED,
    ):
        advance(
            item,
            target,
            buyer_agent=buyer(),
            seller_agent=seller(),
            delegation=delegation(),
            now=NOW,
        )
    assert item.state is CommerceState.BOOKED


def test_negative_unverified_identity_blocks_execution():
    violations = check_invariants(
        tx(),
        buyer_agent=AgentIdentity("buyer-agent", "buyer-org", verified=False),
        seller_agent=seller(),
        delegation=delegation(),
        now=NOW,
    )
    assert "identity is not verified" in violations


def test_negative_delegation_scope_amount_and_expiry_are_enforced():
    assert "capability outside delegation scope" in check_invariants(
        tx(capability_id="PAY"),
        buyer_agent=buyer(),
        seller_agent=seller(),
        delegation=delegation(),
        now=NOW,
    )
    assert "amount exceeds delegation limit" in check_invariants(
        tx(amount=900.0),
        buyer_agent=buyer(),
        seller_agent=seller(),
        delegation=delegation(),
        now=NOW,
    )
    assert "delegation expired" in check_invariants(
        tx(),
        buyer_agent=buyer(),
        seller_agent=seller(),
        delegation=delegation(expires_at=500.0),
        now=NOW,
    )


def test_negative_contract_verification_and_dispute_evidence_are_required():
    booked = tx(state=CommerceState.BOOKED, contract_ref="")
    assert "execution without a contract" in check_invariants(
        booked,
        buyer_agent=buyer(),
        seller_agent=seller(),
        delegation=delegation(),
        now=NOW,
    )
    verified = tx(state=CommerceState.VERIFIED, verification_evidence="")
    assert "completion claimed without independent verification" in check_invariants(
        verified,
        buyer_agent=buyer(),
        seller_agent=seller(),
        delegation=delegation(),
        now=NOW,
    )
    disputed = tx(state=CommerceState.DISPUTED, dispute_ref="")
    assert "dispute is not traceable" in check_invariants(
        disputed,
        buyer_agent=buyer(),
        seller_agent=seller(),
        delegation=delegation(),
        now=NOW,
    )


def test_negative_illegal_transition_is_rejected():
    with pytest.raises(ValueError, match="illegal"):
        advance(
            tx(),
            CommerceState.SETTLED,
            buyer_agent=buyer(),
            seller_agent=seller(),
            delegation=delegation(),
            now=NOW,
        )
