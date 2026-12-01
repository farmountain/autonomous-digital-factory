"""Verified logistics network capstone (W11-D7).

Buyer discovers offers, hard-constraint selection picks one, delegation is
checked, budget is reserved atomically, booking is idempotent, delivery is
verified independently, and settlement follows verification. A provider claim is
not accepted as delivery evidence.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from adf.network.commerce import Budget, ExecutionGateway
from adf.network.models import AgentIdentity, Delegation, Transaction, check_invariants
from adf.network.negotiation import Requirements, ServiceOffer, select
from adf.network.settlement import Settlement, SettlementStatus


@dataclass(frozen=True)
class NetworkRun:
    selected: str
    booked: bool
    verified: bool
    settlement: SettlementStatus
    reasons: tuple[str, ...] = ()


def run(
    offers: list[ServiceOffer],
    requirements: Requirements,
    *,
    delegation: Delegation,
    buyer_agent: AgentIdentity,
    seller_agent: AgentIdentity,
    budget: Budget,
    gateway: ExecutionGateway,
    now: float,
    verify_delivery: Callable[[str], bool],
    buyer_idempotency_key: str,
) -> NetworkRun:
    chosen = select(offers, requirements)
    tx = Transaction(
        transaction_id=f"tx:{chosen.offer_id}",
        buyer_org=buyer_agent.org_id,
        provider_org=seller_agent.org_id,
        capability_id=chosen.capability_id,
        amount=chosen.price,
        contract_ref=f"contract:{chosen.offer_id}",
        delivery_evidence="",
        verification_evidence="",
        settlement_ref="",
    )
    violations = check_invariants(
        tx,
        buyer_agent=buyer_agent,
        seller_agent=seller_agent,
        delegation=delegation,
        now=now,
    )
    if violations:
        return NetworkRun(
            chosen.offer_id, False, False, SettlementStatus.NOT_ELIGIBLE, violations
        )

    booking_key = f"{buyer_idempotency_key}:{chosen.offer_id}"
    gateway.book(
        transaction_id=tx.transaction_id,
        authorized=True,
        amount=chosen.price,
        budget=budget,
        key=booking_key,
        action=lambda: f"booked:{chosen.offer_id}",
    )

    verified = verify_delivery(chosen.provider_id)
    if not verified:
        return NetworkRun(
            chosen.offer_id,
            True,
            False,
            SettlementStatus.NOT_ELIGIBLE,
            ("delivery could not be independently verified",),
        )
    tx.verification_evidence = f"verify:{chosen.offer_id}"
    settlement = Settlement(chosen.price)
    settlement.evaluate(evidence_complete=True)
    return NetworkRun(chosen.offer_id, True, True, settlement.status)
