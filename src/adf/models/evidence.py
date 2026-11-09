from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class EvidenceType(StrEnum):
    UNIT_TEST = "UNIT_TEST"
    INTEGRATION_TEST = "INTEGRATION_TEST"
    STATIC_ANALYSIS = "STATIC_ANALYSIS"
    SECURITY_SCAN = "SECURITY_SCAN"
    MANUAL_REVIEW = "MANUAL_REVIEW"
    BUILD_RESULT = "BUILD_RESULT"


class EvidenceResult(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    ERROR = "ERROR"


class Evidence(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    id: UUID = Field(default_factory=uuid4)

    subject_id: UUID

    evidence_type: EvidenceType

    result: EvidenceResult

    executor: str = Field(min_length=1)

    report_uri: str | None = None

    integrity_hash: str | None = None

    observed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
