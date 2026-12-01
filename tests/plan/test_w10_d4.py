"""W10-D4 — transaction state machine, guards and idempotency."""

from __future__ import annotations

import pytest

from adf.business.transactions import (
    IdempotencyStore,
    InvoiceTransaction,
    TxStatus,
    can_post,
    transition,
)


def transaction(**overrides) -> InvoiceTransaction:
    base = dict(
        transaction_id="tx-1",
        tenant_id="tenant-a",
        status=TxStatus.MATCHED,
        match_status="MATCHED",
        approval_status="APPROVED",
        vendor_active=True,
        duplicate_clear=True,
        authorized=True,
    )
    base.update(overrides)
    return InvoiceTransaction(**base)


def walk(tx: InvoiceTransaction, *targets: TxStatus) -> None:
    for target in targets:
        transition(tx, target)


def test_happy_path_reaches_completed():
    tx = transaction()
    tx.posting_evidence = "erp:1"
    walk(
        tx,
        TxStatus.APPROVAL_PENDING,
        TxStatus.APPROVED,
        TxStatus.POSTING_PENDING,
        TxStatus.POSTED,
    )
    tx.erp_record_ref = "ERP-1"
    walk(
        tx,
        TxStatus.RECONCILED,
        TxStatus.COMPLETED,
    )
    assert tx.status is TxStatus.COMPLETED
    assert len(tx.history) == 6


def test_unknown_outcome_goes_through_reconciliation():
    tx = transaction(status=TxStatus.APPROVED)
    tx.posting_evidence = "erp:1"
    walk(tx, TxStatus.POSTING_PENDING, TxStatus.POSTING_UNKNOWN, TxStatus.RECONCILING)
    tx.erp_record_ref = "ERP-1"
    walk(tx, TxStatus.POSTED, TxStatus.RECONCILED)
    assert tx.status is TxStatus.RECONCILED


def test_negative_rejected_cannot_be_posted():
    tx = transaction(status=TxStatus.REJECTED)
    with pytest.raises(ValueError, match="illegal"):
        transition(tx, TxStatus.POSTED)


def test_negative_posted_cannot_revert_on_retry():
    tx = transaction(status=TxStatus.POSTED, posting_evidence="erp:1")
    with pytest.raises(ValueError, match="illegal"):
        transition(tx, TxStatus.APPROVED)


def test_negative_unapproved_or_duplicate_or_unauthorised_cannot_post():
    for overrides in (
        {"approval_status": "PENDING"},
        {"duplicate_clear": False},
        {"authorized": False},
        {"vendor_active": False},
    ):
        tx = transaction(status=TxStatus.APPROVED, **overrides)
        assert can_post(tx) is False
        with pytest.raises(ValueError, match="not eligible"):
            transition(tx, TxStatus.POSTING_PENDING)


def test_negative_posted_and_reconciled_require_evidence():
    tx = transaction(status=TxStatus.POSTING_PENDING)
    with pytest.raises(ValueError, match="posting evidence"):
        transition(tx, TxStatus.POSTED)
    tx = transaction(status=TxStatus.POSTED, posting_evidence="erp:1")
    with pytest.raises(ValueError, match="ERP record"):
        transition(tx, TxStatus.RECONCILED)


def test_negative_duplicate_command_does_not_repeat_the_effect():
    store = IdempotencyStore()
    calls = []

    def post() -> str:
        calls.append(1)
        return "erp-1"

    first, created = store.execute_once("tx-1:post:v1", post)
    second, created_again = store.execute_once("tx-1:post:v1", post)
    assert (first, second, created, created_again) == ("erp-1", "erp-1", True, False)
    assert len(calls) == 1
