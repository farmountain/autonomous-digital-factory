"""Mutation-killing tests for the approval safety module.

These are deliberately redundant with the behavioural tests: a mutation that
keeps the flow working but changes the binding, a guard, or a required field
must still be caught. Golden vectors pin the hash construction; the reason
table pins every guard to its own condition.
"""

from __future__ import annotations

import pytest

from adf.business.approval import (
    ApprovalContract,
    approval_binding,
    consume,
    verify_approval,
)

BINDING = {
    "tenant_id": "t",
    "invoice_id": "i",
    "invoice_version": "v1",
    "amount": "1.00",
    "currency": "USD",
    "vendor_id": "v",
    "policy_version": "p1",
}


def test_binding_matches_a_frozen_golden_vector():
    assert (
        approval_binding(**BINDING)
        == "9185e9d220c086a692f1735096eb1a15ab941e8be9c0b02e236d5a0f0220f7ca"
    )


@pytest.mark.parametrize("field", sorted(BINDING))
def test_every_binding_field_changes_the_hash(field):
    changed = dict(BINDING)
    changed[field] = changed[field] + "-changed"
    assert approval_binding(**changed) != approval_binding(**BINDING)


def approval(**overrides) -> ApprovalContract:
    data = {
        "approval_id": "AP-1",
        "tenant_id": "t",
        "invoice_id": "i",
        "invoice_version": "v1",
        "transaction_hash": approval_binding(**BINDING),
        "approver_id": "u-manager",
        "approver_role": "finance",
        "policy_version": "p1",
        "approved_at": "2026-12-01T10:00:00+00:00",
        "expires_at": "2026-12-01T12:00:00+00:00",
        "evidence_ref": "evidence/AP-1.json",
        "submitted_by": "u-employee",
    }
    data.update(overrides)
    return ApprovalContract(**data)


def test_valid_approval_has_no_reasons():
    assert (
        verify_approval(
            approval(),
            expected_binding=approval_binding(**BINDING),
            now="2026-12-01T11:00:00+00:00",
        )
        == ()
    )


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        ({"revoked": True}, "approval has been revoked"),
        ({"used": True}, "approval has already been used"),
        ({"expires_at": "2026-12-01T11:00:00+00:00"}, "approval has expired"),
        (
            {"transaction_hash": "different"},
            "approval is bound to a different transaction version",
        ),
        ({"approver_role": "engineering"}, "approver role engineering is not finance"),
        ({"approver_id": "u-employee"}, "approver cannot be the submitter"),
    ],
)
def test_each_guard_produces_its_own_reason(overrides, reason):
    reasons = verify_approval(
        approval(**overrides),
        expected_binding=approval_binding(**BINDING),
        now="2026-12-01T11:00:00+00:00",
    )
    assert reasons == (reason,)


def test_multiple_guards_are_not_collapsed():
    reasons = verify_approval(
        approval(revoked=True, used=True),
        expected_binding="different",
        now="2026-12-01T13:00:00+00:00",
    )
    assert len(reasons) >= 4


@pytest.mark.parametrize(
    "field",
    [
        "approval_id",
        "tenant_id",
        "invoice_id",
        "transaction_hash",
        "approver_id",
        "approver_role",
        "policy_version",
        "evidence_ref",
    ],
)
def test_each_required_field_is_enforced(field):
    with pytest.raises(ValueError, match="approval is missing a required field"):
        approval(**{field: ""})


def test_consume_is_single_use():
    item = approval()
    consume(item)
    assert item.used is True
    with pytest.raises(ValueError, match="already used"):
        consume(item)


def test_constitution_exact_reasons_and_boundary():
    from adf.cec.constitution import Decision, GateResult, decide

    assert decide((), spec_present=False) == (
        Decision.BLOCK,
        ("specification is missing",),
    )
    assert decide((), spec_present=True, budget_exceeded=True) == (
        Decision.BLOCK,
        ("execution budget exceeded",),
    )
    assert decide((), spec_present=True, security_critical_failed=True) == (
        Decision.REJECT,
        ("failed gates: ['security-critical']",),
    )
    assert decide((GateResult("tests", False),), spec_present=True) == (
        Decision.REJECT,
        ("failed gates: ['tests']",),
    )
    assert decide((), spec_present=True, complexity_delta=1)[0] is Decision.REVIEW
    assert decide((), spec_present=True, complexity_delta=0)[0] is Decision.ACCEPT


def test_outbox_publish_skips_published_and_continues():
    from adf.business.saga import Outbox, OutboxEvent

    box = Outbox()
    box.enqueue(OutboxEvent("e1", "t", "x", {}, published=True))
    box.enqueue(OutboxEvent("e2", "t", "y", {}, published=False))
    seen: list[str] = []
    assert box.publish(lambda event: seen.append(event.event_id)) == 1
    assert seen == ["e2"]
    assert box.events["e2"].published is True


def test_reconcile_posting_queries_the_reference():
    from adf.business.saga import PostingOutcome, reconcile_posting

    seen: list[str] = []

    def query(reference: str) -> bool:
        seen.append(reference)
        return True

    assert reconcile_posting(query, "REF-1") is PostingOutcome.POSTED
    assert seen == ["REF-1"]


def test_saga_preserves_the_original_error_text():
    from adf.business.saga import SagaStep, execute_saga

    def boom() -> None:
        raise ValueError("boom")

    result = execute_saga([SagaStep("s1", boom, lambda: None)])
    assert result.original_error == "boom"
