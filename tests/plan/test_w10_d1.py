"""W10-D1 — business ontology and capability contracts."""

from __future__ import annotations

import pytest

from adf.business import (
    BusinessProcess,
    CapabilityContract,
    Domain,
    RiskLevel,
)


def capability(**overrides) -> CapabilityContract:
    base = dict(
        capability_id="POST_INVOICE",
        domain=Domain.FINANCE,
        name="Post invoice",
        description="post an approved invoice into the ERP",
        input_schema={
            "type": "object",
            "properties": {"invoice_id": {"type": "string"}},
        },
        output_schema={"type": "object", "properties": {"erp_id": {"type": "string"}}},
        provider="erp",
        required_permissions=("invoice.post",),
        risk_level=RiskLevel.HIGH,
        evidence_requirements=("erp response", "erp re-read", "audit event"),
        preconditions=("matched", "approved"),
        postconditions=("erp record exists",),
        idempotent=True,
        human_approval_required=True,
    )
    base.update(overrides)
    return CapabilityContract(**base)


def test_capability_carries_contract_and_evidence():
    item = capability()
    assert item.risk_level is RiskLevel.HIGH
    assert item.idempotent is True
    assert "erp re-read" in item.evidence_requirements


def test_process_is_ordered_and_deduplicated():
    process = BusinessProcess(
        process_id="invoice-to-pay",
        domain=Domain.FINANCE,
        name="Invoice to pay",
        capability_ids=("READ_INVOICE", "MATCH_PO", "POST_INVOICE"),
        owner="finance",
    )
    assert process.capability_ids[0] == "READ_INVOICE"


def test_negative_high_risk_capability_needs_permission_and_approval():
    with pytest.raises(ValueError, match="permissions"):
        capability(required_permissions=())
    with pytest.raises(ValueError, match="human approval"):
        capability(human_approval_required=False)


def test_negative_capability_missing_evidence_or_bad_timeout():
    with pytest.raises(ValueError, match="evidence"):
        capability(evidence_requirements=())
    with pytest.raises(ValueError, match="timeout"):
        capability(timeout_seconds=0)


def test_negative_process_without_capabilities_or_with_duplicates():
    with pytest.raises(ValueError, match="at least one capability"):
        BusinessProcess("p", Domain.FINANCE, "P", (), "owner")
    with pytest.raises(ValueError, match="duplicates"):
        BusinessProcess("p", Domain.FINANCE, "P", ("A", "A"), "owner")
