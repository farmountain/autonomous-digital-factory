"""Agentic economy primitives and the six network invariants (W11-D1).

Discovery is a claim, trust is an assessment, execution is a transaction.
The six invariants are checked before a state may advance; a violation blocks
the transition rather than being reported as a warning.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class CommerceState(StrEnum):
    DISCOVERED = "DISCOVERED"
    QUOTED = "QUOTED"
    CONTRACTED = "CONTRACTED"
    BOOKED = "BOOKED"
    DELIVERED = "DELIVERED"
    VERIFIED = "VERIFIED"
    SETTLED = "SETTLED"
    DISPUTED = "DISPUTED"


ALLOWED = {
    CommerceState.DISCOVERED: {CommerceState.QUOTED, CommerceState.DISPUTED},
    CommerceState.QUOTED: {CommerceState.CONTRACTED, CommerceState.DISPUTED},
    CommerceState.CONTRACTED: {CommerceState.BOOKED, CommerceState.DISPUTED},
    CommerceState.BOOKED: {CommerceState.DELIVERED, CommerceState.DISPUTED},
    CommerceState.DELIVERED: {CommerceState.VERIFIED, CommerceState.DISPUTED},
    CommerceState.VERIFIED: {CommerceState.SETTLED, CommerceState.DISPUTED},
    CommerceState.SETTLED: set(),
    CommerceState.DISPUTED: {CommerceState.VERIFIED, CommerceState.SETTLED},
}


@dataclass(frozen=True)
class Organization:
    org_id: str
    name: str
    verified: bool = False


@dataclass(frozen=True)
class AgentIdentity:
    agent_id: str
    org_id: str
    verified: bool = False


@dataclass(frozen=True)
class Delegation:
    delegation_id: str
    principal_org: str
    agent_id: str
    allowed_capabilities: tuple[str, ...]
    max_amount: float
    expires_at: float
    revoked: bool = False


@dataclass(frozen=True)
class Capability:
    capability_id: str
    provider_org: str
    name: str
    verified: bool = False


@dataclass
class Transaction:
    transaction_id: str
    buyer_org: str
    provider_org: str
    capability_id: str
    amount: float
    state: CommerceState = CommerceState.DISCOVERED
    contract_ref: str = ""
    authorization_ref: str = ""
    delivery_evidence: str = ""
    verification_evidence: str = ""
    settlement_ref: str = ""
    dispute_ref: str = ""
    evidence_refs: list[str] = field(default_factory=list)


def check_invariants(
    tx: Transaction,
    *,
    buyer_agent: AgentIdentity,
    seller_agent: AgentIdentity,
    delegation: Delegation | None,
    now: float,
) -> tuple[str, ...]:
    violations: list[str] = []
    if not (buyer_agent.verified and seller_agent.verified):
        violations.append("identity is not verified")
    if delegation is None:
        violations.append("no delegated authority")
    else:
        if delegation.revoked:
            violations.append("delegation revoked")
        if delegation.expires_at <= now:
            violations.append("delegation expired")
        if delegation.agent_id != buyer_agent.agent_id:
            violations.append("delegation names a different agent")
        if tx.capability_id not in delegation.allowed_capabilities:
            violations.append("capability outside delegation scope")
        if tx.amount > delegation.max_amount:
            violations.append("amount exceeds delegation limit")
    if (
        tx.state
        in {
            CommerceState.BOOKED,
            CommerceState.DELIVERED,
            CommerceState.VERIFIED,
            CommerceState.SETTLED,
        }
        and not tx.contract_ref
    ):
        violations.append("execution without a contract")
    if (
        tx.state in {CommerceState.VERIFIED, CommerceState.SETTLED}
        and not tx.verification_evidence
    ):
        violations.append("completion claimed without independent verification")
    if tx.state is CommerceState.SETTLED and not tx.settlement_ref:
        violations.append("settlement without a settlement reference")
    if tx.state is CommerceState.DISPUTED and not tx.dispute_ref:
        violations.append("dispute is not traceable")
    return tuple(violations)


def advance(
    tx: Transaction,
    target: CommerceState,
    *,
    buyer_agent: AgentIdentity,
    seller_agent: AgentIdentity,
    delegation: Delegation | None,
    now: float,
) -> CommerceState:
    if target not in ALLOWED[tx.state]:
        raise ValueError(f"illegal commerce transition {tx.state} -> {target}")
    violations = check_invariants(
        tx,
        buyer_agent=buyer_agent,
        seller_agent=seller_agent,
        delegation=delegation,
        now=now,
    )
    if violations:
        raise ValueError(f"invariant violation: {violations}")
    tx.state = target
    return target
