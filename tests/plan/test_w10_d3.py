"""W10-D3 — three-way matching and reservation concurrency."""

from __future__ import annotations

from decimal import Decimal

import pytest

from adf.business.matching import (
    GoodsReceiptLine,
    InvoiceLine,
    MatchStatus,
    PurchaseOrderLine,
    ReservationConflict,
    ReservationLedger,
    match,
)

D = Decimal


def lines():
    invoice = (InvoiceLine("SKU-1", D("10"), D("1500.00")),)
    po = (PurchaseOrderLine("SKU-1", D("10"), D("1500.00")),)
    receipts = (GoodsReceiptLine("SKU-1", D("10")),)
    return invoice, po, receipts


def test_exact_match_is_matched():
    result = match(*lines())
    assert result.status is MatchStatus.MATCHED
    assert result.exceptions == ()


def test_partial_receipt_is_mismatched_despite_matching_invoice_and_po():
    invoice, po, _ = lines()
    result = match(invoice, po, (GoodsReceiptLine("SKU-1", D("8")),))
    assert result.status is MatchStatus.MISMATCHED
    assert "QUANTITY_MISMATCH" in result.exceptions
    assert result.lines[0].quantity_variance == D("2")


def test_price_tolerance_allows_a_one_cent_difference():
    invoice, po, receipts = lines()
    invoice = (InvoiceLine("SKU-1", D("10"), D("1500.01")),)
    assert match(invoice, po, receipts).status is MatchStatus.MISMATCHED
    assert (
        match(invoice, po, receipts, price_tolerance=D("0.01")).status
        is MatchStatus.MATCHED
    )


def test_missing_po_or_receipt_is_missing_data():
    invoice, _, receipts = lines()
    assert match(invoice, (), receipts).status is MatchStatus.MISSING_DATA
    assert "MISSING_PO" in match(invoice, (), receipts).exceptions
    _, po, _ = lines()
    missing = match(invoice, po, ())
    assert missing.status is MatchStatus.MISSING_DATA
    assert "MISSING_RECEIPT" in missing.exceptions


def test_reservations_prevent_double_allocation():
    ledger = ReservationLedger()
    ledger.register_po("SKU-1", D("10"))
    ledger.reserve("SKU-1", D("8"))
    with pytest.raises(ReservationConflict):
        ledger.reserve("SKU-1", D("3"))
    ledger.reserve("SKU-1", D("2"))
    assert ledger.remaining("SKU-1") == D("0")
    ledger.release("SKU-1", D("2"))
    assert ledger.remaining("SKU-1") == D("2")


def test_negative_invalid_quantities_are_rejected():
    ledger = ReservationLedger()
    with pytest.raises(ValueError, match="positive"):
        ledger.reserve("SKU-1", D("0"))
    with pytest.raises(ValueError, match="negative"):
        ledger.register_po("SKU-1", D("-1"))
