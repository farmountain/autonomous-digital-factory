from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class ArtifactKind(StrEnum):
    APPLICATION = "APPLICATION"
    API = "API"
    AGENT = "AGENT"
    MCP_SERVER = "MCP_SERVER"
    DATASET = "DATASET"
    MODEL = "MODEL"
    DOCUMENT = "DOCUMENT"
    INFRASTRUCTURE = "INFRASTRUCTURE"
    WORKFLOW = "WORKFLOW"


class Artifact(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    id: UUID = Field(default_factory=uuid4)

    name: str = Field(min_length=2, max_length=200)

    kind: ArtifactKind

    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")

    specification: dict[str, object] = Field(default_factory=dict)

    dependency_ids: tuple[UUID, ...] = ()

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
