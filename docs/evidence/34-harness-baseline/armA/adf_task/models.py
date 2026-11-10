"""Pydantic models used by the ADF task state machine."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class _NamedStrEnum(StrEnum):
    """A string enum that also accepts its member names case-insensitively."""

    @classmethod
    def _missing_(cls, value: object) -> Any:
        if isinstance(value, str):
            name = value.strip().replace("-", "_").replace(" ", "_").upper()
            return cls.__members__.get(name)
        return None


class TaskStatus(_NamedStrEnum):
    CREATED = "created"
    PLANNED = "planned"
    READY = "ready"
    EXECUTING = "executing"
    VERIFYING = "verifying"
    ACCEPTED = "accepted"
    FAILED = "failed"
    CANCELLED = "cancelled"


class EvidenceType(_NamedStrEnum):
    UNIT_TEST = "unit_test"
    INTEGRATION_TEST = "integration_test"
    STATIC_ANALYSIS = "static_analysis"
    SECURITY_SCAN = "security_scan"
    MANUAL_REVIEW = "manual_review"
    BUILD_RESULT = "build_result"


class EvidenceResult(_NamedStrEnum):
    PASS = "pass"
    FAIL = "fail"
    ERROR = "error"


def utc_now() -> datetime:
    """Return the current time as a timezone-aware UTC datetime."""

    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    """Normalise an aware datetime to UTC; treat naive values as UTC."""

    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


_MODEL_CONFIG = ConfigDict(
    extra="forbid",
    frozen=True,
    str_strip_whitespace=True,
    validate_default=True,
)


class Evidence(BaseModel):
    """A verifiable observation about a task."""

    model_config = _MODEL_CONFIG

    id: UUID = Field(default_factory=uuid4)
    subject_id: UUID
    evidence_type: EvidenceType
    result: EvidenceResult
    executor: str = Field(min_length=1)


class Task(BaseModel):
    """A task moving through the ADF workflow."""

    model_config = _MODEL_CONFIG

    id: UUID = Field(default_factory=uuid4)
    title: str = Field(min_length=1)
    description: str
    status: TaskStatus = TaskStatus.CREATED
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    # Transition metadata.  These are intentionally part of the model so that
    # evidence and failure information can be retained alongside the task.
    evidence: tuple[Evidence, ...] = ()
    failure_reason: str | None = None
    retry_count: int = Field(default=0, ge=0)

    @field_validator("created_at", "updated_at")
    @classmethod
    def _normalise_timestamps(cls, value: datetime) -> datetime:
        return _as_utc(value)

    @model_validator(mode="after")
    def _check_timestamps(self) -> Task:
        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot be earlier than created_at")
        return self


__all__ = [
    "Evidence",
    "EvidenceResult",
    "EvidenceType",
    "Task",
    "TaskStatus",
    "utc_now",
]
