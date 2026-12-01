"""Digital asset ontology (W8-D1).

An asset is identified by (tenant, asset_id, version), typed, lifecycle-bound
and connected by explicit versioned relationships. The ontology is intentionally
small: eight types, four lifecycle states, four relationship kinds.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum

_SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


class AssetType(StrEnum):
    SOFTWARE = "SOFTWARE"
    API = "API"
    MCP_SERVER = "MCP_SERVER"
    AGENT = "AGENT"
    DATA_PIPELINE = "DATA_PIPELINE"
    MODEL = "MODEL"
    KNOWLEDGE_BASE = "KNOWLEDGE_BASE"
    INFRASTRUCTURE = "INFRASTRUCTURE"


class Lifecycle(StrEnum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    DEPRECATED = "DEPRECATED"
    RETIRED = "RETIRED"


ALLOWED_LIFECYCLE = {
    Lifecycle.DRAFT: {Lifecycle.ACTIVE, Lifecycle.RETIRED},
    Lifecycle.ACTIVE: {Lifecycle.DEPRECATED, Lifecycle.RETIRED},
    Lifecycle.DEPRECATED: {Lifecycle.RETIRED, Lifecycle.ACTIVE},
    Lifecycle.RETIRED: set(),
}


class Relation(StrEnum):
    DEPENDS_ON = "DEPENDS_ON"
    IMPLEMENTS = "IMPLEMENTS"
    EXPOSES = "EXPOSES"
    COMPOSES = "COMPOSES"


class AssetOperation(StrEnum):
    CREATE = "CREATE"
    MODIFY = "MODIFY"
    COMPOSE = "COMPOSE"
    CONFIGURE = "CONFIGURE"
    EXECUTE = "EXECUTE"


@dataclass(frozen=True)
class AssetIdentity:
    tenant_id: str
    asset_id: str
    asset_type: AssetType
    name: str
    version: str

    def __post_init__(self) -> None:
        if not all((self.tenant_id, self.asset_id, self.name)):
            raise ValueError("asset identity requires tenant, id and name")
        if not _SEMVER.match(self.version):
            raise ValueError("asset version must be MAJOR.MINOR.PATCH")

    @property
    def key(self) -> str:
        return f"{self.tenant_id}/{self.asset_id}@{self.version}"


@dataclass(frozen=True)
class AssetRelationship:
    source_key: str
    relation: Relation
    target_key: str

    def __post_init__(self) -> None:
        if not self.source_key or not self.target_key:
            raise ValueError("relationship requires both endpoints")
        if self.source_key == self.target_key:
            raise ValueError("an asset cannot relate to itself")


@dataclass
class AssetRecord:
    identity: AssetIdentity
    lifecycle: Lifecycle = Lifecycle.DRAFT
    relationships: list[AssetRelationship] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)

    def transition(self, target: Lifecycle) -> None:
        if target not in ALLOWED_LIFECYCLE[self.lifecycle]:
            raise ValueError(f"illegal asset transition {self.lifecycle} -> {target}")
        self.lifecycle = target

    def relate(self, relationship: AssetRelationship) -> None:
        if relationship.source_key != self.identity.key:
            raise ValueError("relationship source must be this asset")
        if relationship in self.relationships:
            return
        self.relationships.append(relationship)

    def dependencies(self) -> tuple[str, ...]:
        return tuple(
            relationship.target_key
            for relationship in self.relationships
            if relationship.relation is Relation.DEPENDS_ON
        )
