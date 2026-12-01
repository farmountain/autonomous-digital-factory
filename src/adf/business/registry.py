"""Capability registry, MCP tool surface and authorization (W10-D2).

Semantic discovery proposes; a deterministic registry and policy decision
dispose. A capability that is not registered cannot be called, and high-risk
capabilities require both the permission and an approval reference.
"""

from __future__ import annotations

from dataclasses import dataclass

from adf.business.ontology import CapabilityContract, Domain, RiskLevel


@dataclass(frozen=True)
class CallerContext:
    principal_id: str
    tenant_id: str
    permissions: tuple[str, ...]


@dataclass(frozen=True)
class AuthorizationDecision:
    allowed: bool
    reasons: tuple[str, ...] = ()


class CapabilityRegistry:
    def __init__(self) -> None:
        self._contracts: dict[str, CapabilityContract] = {}

    def add(self, contract: CapabilityContract) -> None:
        if contract.capability_id in self._contracts:
            raise ValueError(f"capability {contract.capability_id} already registered")
        self._contracts[contract.capability_id] = contract

    def get(self, capability_id: str) -> CapabilityContract:
        try:
            return self._contracts[capability_id]
        except KeyError as error:
            raise ValueError(f"unregistered capability {capability_id}") from error

    def discover(
        self, *, domain: Domain | None = None, max_risk: RiskLevel | None = None
    ) -> tuple[CapabilityContract, ...]:
        order = list(RiskLevel)
        items = [
            contract
            for contract in self._contracts.values()
            if (domain is None or contract.domain is domain)
            and (
                max_risk is None
                or order.index(contract.risk_level) <= order.index(max_risk)
            )
        ]
        return tuple(sorted(items, key=lambda item: item.capability_id))

    def authorize(
        self,
        caller: CallerContext,
        capability_id: str,
        *,
        resource_tenant: str,
        approval_ref: str = "",
    ) -> AuthorizationDecision:
        contract = self.get(capability_id)
        reasons: list[str] = []
        if caller.tenant_id != resource_tenant:
            reasons.append("caller tenant does not own the resource")
        missing = set(contract.required_permissions) - set(caller.permissions)
        if missing:
            reasons.append(f"missing permissions: {sorted(missing)}")
        if contract.human_approval_required and not approval_ref:
            reasons.append("human approval reference required")
        return AuthorizationDecision(not reasons, tuple(reasons))

    def mcp_tool(self, capability_id: str) -> dict:
        contract = self.get(capability_id)
        schema = dict(contract.input_schema)
        schema["additionalProperties"] = False
        return {
            "name": contract.capability_id.lower(),
            "description": contract.description,
            "inputSchema": schema,
        }
