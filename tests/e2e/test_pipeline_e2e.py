"""End-to-end pipeline test with negative controls."""

from __future__ import annotations

from decimal import Decimal

from adf.audit.hash_chain import HashChain, verify
from adf.business.approval import ApprovalContract, approval_binding
from adf.business.invoice_flow import FakeErp, InvoiceCase, process
from adf.e2e.pipeline import NOW, _invoice_case, run_scenario


def test_end_to_end_scenario_passes_every_stage():
    report = run_scenario()
    assert report.passed, [stage for stage in report.stages if not stage.passed]
    names = [stage.name for stage in report.stages]
    assert names == [
        "approval",
        "invoice_flow",
        "posting_idempotent",
        "evidence_graph",
        "audit_chain",
        "outcome",
        "release_gate",
        "cec_verdict",
    ]


def test_negative_tenant_mismatch_is_denied_before_posting():
    case = _invoice_case()
    binding = approval_binding(
        tenant_id=case.tenant_id,
        invoice_id=case.invoice_id,
        invoice_version=case.invoice_version,
        amount=str(case.amount),
        currency=case.currency,
        vendor_id=case.vendor_id,
        policy_version="policy-v1",
    )
    approval = ApprovalContract(
        approval_id="AP-1",
        tenant_id=case.tenant_id,
        invoice_id=case.invoice_id,
        invoice_version=case.invoice_version,
        transaction_hash=binding,
        approver_id="u-manager",
        approver_role="finance",
        policy_version="policy-v1",
        approved_at="2026-12-01T10:00:00+00:00",
        expires_at="2026-12-01T12:00:00+00:00",
        evidence_ref="evidence/AP-1.json",
        submitted_by="u-employee",
    )
    erp = FakeErp()
    result = process(case, approval, erp, now=NOW, caller_tenant="tenant-b")
    assert result.status == "DENIED"
    assert erp.records == {}


def test_negative_tampered_audit_record_is_detected():
    chain = HashChain()
    chain.append({"event": "a"})
    chain.append({"event": "b"})
    assert verify(chain.records) == []
    chain.records[0].payload["event"] = "tampered"
    assert verify(chain.records)


def test_negative_approval_is_single_use_across_replays():
    case = _invoice_case()
    binding = approval_binding(
        tenant_id=case.tenant_id,
        invoice_id=case.invoice_id,
        invoice_version=case.invoice_version,
        amount=str(case.amount),
        currency=case.currency,
        vendor_id=case.vendor_id,
        policy_version="policy-v1",
    )
    approval = ApprovalContract(
        approval_id="AP-1",
        tenant_id=case.tenant_id,
        invoice_id=case.invoice_id,
        invoice_version=case.invoice_version,
        transaction_hash=binding,
        approver_id="u-manager",
        approver_role="finance",
        policy_version="policy-v1",
        approved_at="2026-12-01T10:00:00+00:00",
        expires_at="2026-12-01T12:00:00+00:00",
        evidence_ref="evidence/AP-1.json",
        submitted_by="u-employee",
    )
    erp = FakeErp()
    first = process(case, approval, erp, now=NOW, caller_tenant="tenant-a")
    assert first.accepted is True and approval.used is True
    second = process(case, approval, erp, now=NOW, caller_tenant="tenant-a")
    assert second.status == "REAPPROVAL_REQUIRED"
    assert len(erp.records) == 1


def test_negative_changed_amount_invalidates_approval():
    case = _invoice_case()
    binding = approval_binding(
        tenant_id=case.tenant_id,
        invoice_id=case.invoice_id,
        invoice_version=case.invoice_version,
        amount="100.00",
        currency=case.currency,
        vendor_id=case.vendor_id,
        policy_version="policy-v1",
    )
    approval = ApprovalContract(
        approval_id="AP-1",
        tenant_id=case.tenant_id,
        invoice_id=case.invoice_id,
        invoice_version="v1",
        transaction_hash=binding,
        approver_id="u-manager",
        approver_role="finance",
        policy_version="policy-v1",
        approved_at="2026-12-01T10:00:00+00:00",
        expires_at="2026-12-01T12:00:00+00:00",
        evidence_ref="evidence/AP-1.json",
        submitted_by="u-employee",
    )
    changed = InvoiceCase(**{**case.__dict__, "amount": Decimal("100.01")})
    result = process(changed, approval, FakeErp(), now=NOW, caller_tenant="tenant-a")
    assert result.status == "REAPPROVAL_REQUIRED"
