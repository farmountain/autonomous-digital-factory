"""Immutable Pydantic models for the ADF task workflow."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class TaskStatus(str, Enum):
    """Lifecycle states of a task."""

    CREATED = "CREATED"
    PLANNED = "PLANNED"
    READY = "READY"
    EXECUTING = "EXECUTING"
    VERIFYING = "VERIFYING"
    ACCEPTED = "ACCEPTED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class EvidenceType(str, Enum):
    """Kinds of evidence an executor can produce."""

    UNIT_TEST = "UNIT_TEST"
    INTEGRATION_TEST = "INTEGRATION_TEST"
    STATIC_ANALYSIS = "STATIC_ANALYSIS"
    SECURITY_SCAN = "SECURITY_SCAN"
    MANUAL_REVIEW = "MANUAL_REVIEW"
    BUILD_RESULT = "BUILD_RESULT"


class EvidenceResult(str, Enum):
    """Outcome recorded by a piece of evidence."""

    PASS = "PASS"
    FAIL = "FAIL"
    ERROR = "ERROR"


def _utcnow() -> datetime:
    """Return the current timezone-aware UTC datetime."""
    return datetime.now(UTC)


class Task(BaseModel):
    """A task in the workflow. Immutable once constructed."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: UUID = Field(default_factory=uuid4)
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=5000)
    status: TaskStatus = TaskStatus.CREATED
    acceptance_criteria: tuple[str, ...] = ()
    dependency_ids: tuple[UUID, ...] = ()
    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: datetime = Field(default_factory=_utcnow)


class Evidence(BaseModel):
    """Verification evidence attached to a task. Immutable once constructed."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: UUID = Field(default_factory=uuid4)
    subject_id: UUID
    evidence_type: EvidenceType
    result: EvidenceResult
    executor: str = Field(min_length=1)
    report_uri: str | None = None
    integrity_hash: str | None = None
    observed_at: datetime = Field(default_factory=_utcnow)
