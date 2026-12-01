"""Version-bound human approval for financial actions (W10-D5).

An approval is bound to a hash of the transaction fields it approved. Any change
to amount, version, vendor or policy invalidates it; an approval expires, can be
revoked, can be used once, and cannot be self-approved.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass


def approval_binding(
    *,
    tenant_id: str,
    invoice_id: str,
    invoice_version: str,
    amount: str,
    currency: str,
    vendor_id: str,
    policy_version: str,
) -> str:
    material = json.dumps(
        [
            tenant_id,
            invoice_id,
            invoice_version,
            amount,
            currency,
            vendor_id,
            policy_version,
        ],
        separators=(",", ":"),
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


@dataclass
class ApprovalContract:
    approval_id: str
    tenant_id: str
    invoice_id: str
    invoice_version: str
    transaction_hash: str
    approver_id: str
    approver_role: str
    policy_version: str
    approved_at: str
    expires_at: str
    evidence_ref: str
    submitted_by: str
    decision: str = "APPROVED"
    revoked: bool = False
    used: bool = False

    def __post_init__(self) -> None:
        required = (
            self.approval_id,
            self.tenant_id,
            self.invoice_id,
            self.transaction_hash,
            self.approver_id,
            self.approver_role,
            self.policy_version,
            self.evidence_ref,
        )
        if not all(required):
            raise ValueError("approval is missing a required field")
        if self.decision != "APPROVED":
            raise ValueError("only APPROVED records may authorize execution")


def verify_approval(
    approval: ApprovalContract,
    *,
    expected_binding: str,
    now: str,
    required_role: str = "finance",
) -> tuple[str, ...]:
    reasons: list[str] = []
    if approval.decision != "APPROVED":
        reasons.append("decision is not APPROVED")
    if approval.revoked:
        reasons.append("approval has been revoked")
    if approval.used:
        reasons.append("approval has already been used")
    if approval.expires_at <= now:
        reasons.append("approval has expired")
    if approval.transaction_hash != expected_binding:
        reasons.append("approval is bound to a different transaction version")
    if approval.approver_role != required_role:
        reasons.append(f"approver role {approval.approver_role} is not {required_role}")
    if approval.approver_id == approval.submitted_by:
        reasons.append("approver cannot be the submitter")
    return tuple(reasons)


def consume(approval: ApprovalContract) -> None:
    if approval.used:
        raise ValueError("approval already used")
    approval.used = True
