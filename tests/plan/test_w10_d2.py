"""W10-D2 — capability registry, MCP tool contract and authorization."""

from __future__ import annotations

import pytest

from adf.business.ontology import CapabilityContract, Domain, RiskLevel
from adf.business.registry import CallerContext, CapabilityRegistry


def contract(
    capability_id="POST_INVOICE", risk=RiskLevel.HIGH, approval=True
) -> CapabilityContract:
    return CapabilityContract(
        capability_id=capability_id,
        domain=Domain.FINANCE,
        name=capability_id,
        description="post invoice",
        input_schema={
            "type": "object",
            "properties": {"invoice_id": {"type": "string"}},
        },
        output_schema={"type": "object"},
        provider="erp",
        required_permissions=("invoice.post",),
        risk_level=risk,
        evidence_requirements=("erp response",),
        idempotent=True,
        human_approval_required=approval,
    )


def caller(**overrides) -> CallerContext:
    base = dict(
        principal_id="agent-1", tenant_id="tenant-a", permissions=("invoice.post",)
    )
    base.update(overrides)
    return CallerContext(**base)


def registry() -> CapabilityRegistry:
    item = CapabilityRegistry()
    item.add(contract())
    item.add(contract("READ_VENDOR", risk=RiskLevel.LOW, approval=False))
    return item


def test_discovery_filters_domain_and_risk():
    found = registry().discover(domain=Domain.FINANCE, max_risk=RiskLevel.LOW)
    assert [item.capability_id for item in found] == ["READ_VENDOR"]


def test_authorization_allows_permitted_caller_with_approval():
    decision = registry().authorize(
        caller(), "POST_INVOICE", resource_tenant="tenant-a", approval_ref="ap-1"
    )
    assert decision.allowed is True


def test_mcp_tool_schema_forbids_extra_properties():
    tool = registry().mcp_tool("POST_INVOICE")
    assert tool["name"] == "post_invoice"
    assert tool["inputSchema"]["additionalProperties"] is False


def test_negative_unregistered_or_cross_tenant_is_denied():
    with pytest.raises(ValueError, match="unregistered"):
        registry().authorize(caller(), "DELETE_LEDGER", resource_tenant="tenant-a")
    decision = registry().authorize(
        caller(), "POST_INVOICE", resource_tenant="tenant-b", approval_ref="ap-1"
    )
    assert decision.allowed is False
    assert "tenant" in decision.reasons[0]


def test_negative_missing_permission_or_approval_is_denied():
    item = registry()
    no_permission = item.authorize(
        caller(permissions=()),
        "POST_INVOICE",
        resource_tenant="tenant-a",
        approval_ref="ap-1",
    )
    assert no_permission.allowed is False
    no_approval = item.authorize(caller(), "POST_INVOICE", resource_tenant="tenant-a")
    assert any("approval" in reason for reason in no_approval.reasons)
