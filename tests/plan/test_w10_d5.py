"""W10-D5 — approval binding, expiry, revocation, separation of duties."""

from __future__ import annotations

import pytest

from adf.business.approval import (
    ApprovalContract,
    approval_binding,
    consume,
    verify_approval,
)

BINDING = approval_binding(
    tenant_id="tenant-a",
    invoice_id="INV-1",
    invoice_version="3",
    amount="5000.00",
    currency="SGD",
    vendor_id="V-1",
    policy_version="policy-v1",
)


def approval(**overrides) -> ApprovalContract:
    base = dict(
        approval_id="ap-1",
        tenant_id="tenant-a",
        invoice_id="INV-1",
        invoice_version="3",
        transaction_hash=BINDING,
        approver_id="manager-1",
        approver_role="finance",
        policy_version="policy-v1",
        approved_at="2026-02-01T00:00:00+00:00",
        expires_at="2026-02-02T00:00:00+00:00",
        evidence_ref="workflow:ap-1",
        submitted_by="agent-1",
    )
    base.update(overrides)
    return ApprovalContract(**base)


def test_valid_approval_authorizes_once():
    item = approval()
    assert (
        verify_approval(item, expected_binding=BINDING, now="2026-02-01T12:00:00+00:00")
        == ()
    )
    consume(item)
    assert item.used is True
    assert any(
        "used" in reason
        for reason in verify_approval(
            item, expected_binding=BINDING, now="2026-02-01T12:30:00+00:00"
        )
    )


def test_negative_changed_amount_invalidates_the_binding():
    changed = approval_binding(
        tenant_id="tenant-a",
        invoice_id="INV-1",
        invoice_version="3",
        amount="15000.00",
        currency="SGD",
        vendor_id="V-1",
        policy_version="policy-v1",
    )
    reasons = verify_approval(
        approval(), expected_binding=changed, now="2026-02-01T12:00:00+00:00"
    )
    assert any("different transaction" in reason for reason in reasons)


def test_negative_expired_revoked_and_self_approved_are_rejected():
    assert any(
        "expired" in reason
        for reason in verify_approval(
            approval(), expected_binding=BINDING, now="2026-03-01T00:00:00+00:00"
        )
    )
    assert any(
        "revoked" in reason
        for reason in verify_approval(
            approval(revoked=True),
            expected_binding=BINDING,
            now="2026-02-01T12:00:00+00:00",
        )
    )
    assert any(
        "submitter" in reason
        for reason in verify_approval(
            approval(approver_id="agent-1"),
            expected_binding=BINDING,
            now="2026-02-01T12:00:00+00:00",
        )
    )


def test_negative_wrong_role_or_reuse_is_rejected():
    assert any(
        "role" in reason
        for reason in verify_approval(
            approval(approver_role="engineer"),
            expected_binding=BINDING,
            now="2026-02-01T12:00:00+00:00",
        )
    )
    item = approval()
    consume(item)
    with pytest.raises(ValueError, match="already used"):
        consume(item)
