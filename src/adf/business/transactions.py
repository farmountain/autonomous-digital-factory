"""Business transaction state machine (W10-D4).

Workflow state and transaction state are different things. This machine guards
business transitions; an agent retry cannot move POSTED back to APPROVED, and a
posting transition requires every business precondition plus evidence.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class TxStatus(StrEnum):
    RECEIVED = "RECEIVED"
    EXTRACTED = "EXTRACTED"
    VALIDATED = "VALIDATED"
    MATCHING = "MATCHING"
    MATCHED = "MATCHED"
    EXCEPTION = "EXCEPTION"
    APPROVAL_PENDING = "APPROVAL_PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    POSTING_PENDING = "POSTING_PENDING"
    POSTING_UNKNOWN = "POSTING_UNKNOWN"
    RECONCILING = "RECONCILING"
    POSTED = "POSTED"
    NOT_POSTED = "NOT_POSTED"
    RECONCILED = "RECONCILED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    MANUAL_REVIEW = "MANUAL_REVIEW"


ALLOWED = {
    TxStatus.RECEIVED: {TxStatus.EXTRACTED, TxStatus.CANCELLED},
    TxStatus.EXTRACTED: {TxStatus.VALIDATED, TxStatus.EXCEPTION, TxStatus.CANCELLED},
    TxStatus.VALIDATED: {TxStatus.MATCHING, TxStatus.EXCEPTION},
    TxStatus.MATCHING: {TxStatus.MATCHED, TxStatus.EXCEPTION},
    TxStatus.MATCHED: {TxStatus.APPROVAL_PENDING, TxStatus.REJECTED},
    TxStatus.EXCEPTION: {TxStatus.MATCHING, TxStatus.MANUAL_REVIEW, TxStatus.REJECTED},
    TxStatus.APPROVAL_PENDING: {
        TxStatus.APPROVED,
        TxStatus.REJECTED,
        TxStatus.MANUAL_REVIEW,
    },
    TxStatus.APPROVED: {TxStatus.POSTING_PENDING, TxStatus.REJECTED},
    TxStatus.REJECTED: {TxStatus.CANCELLED},
    TxStatus.POSTING_PENDING: {
        TxStatus.POSTED,
        TxStatus.POSTING_UNKNOWN,
        TxStatus.NOT_POSTED,
    },
    TxStatus.POSTING_UNKNOWN: {TxStatus.RECONCILING, TxStatus.MANUAL_REVIEW},
    TxStatus.RECONCILING: {
        TxStatus.POSTED,
        TxStatus.NOT_POSTED,
        TxStatus.MANUAL_REVIEW,
    },
    TxStatus.POSTED: {TxStatus.RECONCILED},
    TxStatus.NOT_POSTED: {TxStatus.POSTING_PENDING, TxStatus.MANUAL_REVIEW},
    TxStatus.RECONCILED: {TxStatus.COMPLETED, TxStatus.MANUAL_REVIEW},
    TxStatus.COMPLETED: set(),
    TxStatus.CANCELLED: set(),
    TxStatus.MANUAL_REVIEW: {TxStatus.POSTING_PENDING, TxStatus.CANCELLED},
}


@dataclass
class InvoiceTransaction:
    transaction_id: str
    tenant_id: str
    status: TxStatus = TxStatus.RECEIVED
    match_status: str = ""
    approval_status: str = ""
    vendor_active: bool = False
    duplicate_clear: bool = False
    authorized: bool = False
    posting_evidence: str = ""
    erp_record_ref: str = ""
    history: list[str] = field(default_factory=list)


def can_post(tx: InvoiceTransaction) -> bool:
    return all(
        (
            tx.match_status == "MATCHED",
            tx.approval_status == "APPROVED",
            tx.vendor_active,
            tx.duplicate_clear,
            tx.authorized,
        )
    )


def transition(tx: InvoiceTransaction, target: TxStatus) -> TxStatus:
    if target not in ALLOWED[tx.status]:
        raise ValueError(f"illegal transaction transition {tx.status} -> {target}")
    if target is TxStatus.POSTING_PENDING and not can_post(tx):
        raise ValueError("transaction is not eligible for posting")
    if target is TxStatus.POSTED and not tx.posting_evidence:
        raise ValueError("POSTED requires posting evidence")
    if target is TxStatus.RECONCILED and not tx.erp_record_ref:
        raise ValueError("RECONCILED requires an ERP record reference")
    tx.history.append(f"{tx.status.value}->{target.value}")
    tx.status = target
    return target


class IdempotencyStore:
    def __init__(self) -> None:
        self._results: dict[str, object] = {}

    def execute_once(self, key: str, action):
        if key in self._results:
            return self._results[key], False
        result = action()
        self._results[key] = result
        return result, True
