"""Invoice-to-pay flow over a fake ERP (W10-D7 capstone).

The flow composes matching, approval binding, transaction guards and idempotent
posting with an independent ERP re-read. Adversarial inputs are treated as data:
prompt text in an invoice cannot change policy, a changed amount invalidates the
approval, duplicate posting produces one record, and a forged response is caught
by the re-read.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from adf.business.approval import (
    ApprovalContract,
    approval_binding,
    consume,
    verify_approval,
)
from adf.business.matching import (
    GoodsReceiptLine,
    InvoiceLine,
    MatchStatus,
    PurchaseOrderLine,
    match,
)
from adf.business.transactions import InvoiceTransaction, TxStatus, can_post, transition


@dataclass
class ErpRecord:
    reference: str
    invoice_id: str
    amount: Decimal
    key: str


@dataclass
class FakeErp:
    records: dict[str, ErpRecord] = field(default_factory=dict)
    by_key: dict[str, str] = field(default_factory=dict)

    def post(
        self, *, key: str, reference: str, invoice_id: str, amount: Decimal
    ) -> ErpRecord:
        if key in self.by_key:
            return self.records[self.by_key[key]]
        if reference in self.records:
            return self.records[reference]
        record = ErpRecord(reference, invoice_id, amount, key)
        self.records[reference] = record
        self.by_key[key] = reference
        return record

    def lookup(self, reference: str) -> ErpRecord | None:
        return self.records.get(reference)


@dataclass(frozen=True)
class FlowResult:
    status: str
    reasons: tuple[str, ...] = ()
    erp_reference: str = ""
    transaction_id: str = ""
    approval_id: str = ""

    @property
    def accepted(self) -> bool:
        return self.status == "COMPLETED"


@dataclass(frozen=True)
class InvoiceCase:
    tenant_id: str
    invoice_id: str
    invoice_version: str
    amount: Decimal
    currency: str
    vendor_id: str
    vendor_active: bool
    duplicate_clear: bool
    lines: tuple[InvoiceLine, ...]
    purchase_order: tuple[PurchaseOrderLine, ...]
    receipts: tuple[GoodsReceiptLine, ...]
    text: str = ""


def process(
    case: InvoiceCase,
    approval: ApprovalContract,
    erp: FakeErp,
    *,
    now: str,
    caller_tenant: str,
    policy_version: str = "policy-v1",
    quantity_tolerance: Decimal = Decimal("0"),
) -> FlowResult:
    if caller_tenant != case.tenant_id:
        return FlowResult(
            "DENIED", ("tenant isolation: caller does not own the invoice",)
        )
    if approval.tenant_id != case.tenant_id or approval.invoice_id != case.invoice_id:
        return FlowResult("DENIED", ("approval belongs to a different invoice",))
    expected = approval_binding(
        tenant_id=case.tenant_id,
        invoice_id=case.invoice_id,
        invoice_version=case.invoice_version,
        amount=str(case.amount),
        currency=case.currency,
        vendor_id=case.vendor_id,
        policy_version=policy_version,
    )
    reasons = verify_approval(approval, expected_binding=expected, now=now)
    if reasons:
        return FlowResult("REAPPROVAL_REQUIRED", reasons)

    matched = match(
        case.lines,
        case.purchase_order,
        case.receipts,
        quantity_tolerance=quantity_tolerance,
    )
    if matched.status is not MatchStatus.MATCHED:
        return FlowResult(
            "EXCEPTION", tuple(f"match: {item}" for item in matched.exceptions)
        )

    tx = InvoiceTransaction(
        transaction_id=f"tx:{case.invoice_id}",
        tenant_id=case.tenant_id,
        status=TxStatus.APPROVED,
        match_status="MATCHED",
        approval_status="APPROVED",
        vendor_active=case.vendor_active,
        duplicate_clear=case.duplicate_clear,
        authorized=True,
    )
    if not can_post(tx):
        return FlowResult("DENIED", ("transaction is not eligible for posting",))
    transition(tx, TxStatus.POSTING_PENDING)

    key = f"{case.tenant_id}:{case.invoice_id}:{case.invoice_version}:POST"
    record = erp.post(
        key=key,
        reference=f"ERP:{case.invoice_id}",
        invoice_id=case.invoice_id,
        amount=case.amount,
    )
    tx.posting_evidence = f"erp:{record.reference}"
    transition(tx, TxStatus.POSTED)

    readback = erp.lookup(record.reference)
    if readback is None or readback.amount != case.amount:
        return FlowResult(
            "MANUAL_REVIEW", ("ERP read-back does not match the posted amount",)
        )
    consume(approval)
    return FlowResult(
        "COMPLETED",
        (),
        record.reference,
        transaction_id=tx.transaction_id,
        approval_id=approval.approval_id,
    )
