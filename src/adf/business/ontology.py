"""Business process ontology and capability contract (W10-D1).

Domain -> Process -> Capability -> Action. A capability contract names its
provider, permissions, risk, preconditions, postconditions and evidence; a high
risk capability must declare permissions and evidence explicitly.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Domain(StrEnum):
    FINANCE = "FINANCE"
    PROCUREMENT = "PROCUREMENT"
    SALES = "SALES"
    HR = "HR"


class RiskLevel(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class TransactionStatus(StrEnum):
    RECEIVED = "RECEIVED"
    VALIDATED = "VALIDATED"
    MATCHED = "MATCHED"
    APPROVED = "APPROVED"
    POSTED = "POSTED"
    RECONCILED = "RECONCILED"


@dataclass(frozen=True)
class CapabilityContract:
    capability_id: str
    domain: Domain
    name: str
    description: str
    input_schema: dict
    output_schema: dict
    provider: str
    required_permissions: tuple[str, ...]
    risk_level: RiskLevel
    evidence_requirements: tuple[str, ...]
    preconditions: tuple[str, ...] = ()
    postconditions: tuple[str, ...] = ()
    idempotent: bool = False
    human_approval_required: bool = False
    timeout_seconds: int = 30
    version: str = "1.0.0"

    def __post_init__(self) -> None:
        if not all((self.capability_id, self.name, self.provider)):
            raise ValueError("capability requires id, name and provider")
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if not self.evidence_requirements:
            raise ValueError("capability must declare evidence requirements")
        if self.risk_level in {RiskLevel.HIGH, RiskLevel.CRITICAL}:
            if not self.required_permissions:
                raise ValueError("high-risk capability must declare permissions")
            if not self.human_approval_required:
                raise ValueError("high-risk capability must require human approval")


@dataclass(frozen=True)
class BusinessEntity:
    entity_id: str
    entity_type: str
    tenant_id: str
    attributes: dict


@dataclass(frozen=True)
class BusinessAction:
    action_id: str
    capability_id: str
    actor: str
    evidence_refs: tuple[str, ...] = ()


@dataclass(frozen=True)
class BusinessProcess:
    process_id: str
    domain: Domain
    name: str
    capability_ids: tuple[str, ...]
    owner: str

    def __post_init__(self) -> None:
        if not self.process_id or not self.name or not self.owner:
            raise ValueError("process requires id, name and owner")
        if not self.capability_ids:
            raise ValueError("process requires at least one capability")
        if len(set(self.capability_ids)) != len(self.capability_ids):
            raise ValueError("process capability list contains duplicates")
