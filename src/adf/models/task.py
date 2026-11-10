from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TaskStatus(StrEnum):
    CREATED = "CREATED"
    PLANNED = "PLANNED"
    READY = "READY"
    EXECUTING = "EXECUTING"
    VERIFYING = "VERIFYING"
    ACCEPTED = "ACCEPTED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class TaskPriority(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class Task(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    id: UUID = Field(default_factory=uuid4)

    title: str = Field(min_length=3, max_length=200)

    description: str = Field(
        default="",
        max_length=5000,
    )

    status: TaskStatus = TaskStatus.CREATED

    priority: TaskPriority = TaskPriority.MEDIUM

    acceptance_criteria: tuple[str, ...] = ()

    dependency_ids: tuple[UUID, ...] = ()

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @model_validator(mode="after")
    def reject_constructed_accepted(self) -> Task:
        """INV-004 at the model boundary: ACCEPTED is never constructible.

        A Task may reach ACCEPTED only through transition_task (which checks
        for bound PASS evidence) or through Task.rehydrate() (which loads a
        row already accepted and stored). Direct construction with
        status=ACCEPTED fabricates acceptance with no evidence, so it is
        rejected here. Other statuses are untouched: tests and scripts
        legitimately construct VERIFYING/EXECUTING tasks.
        """
        if self.status is TaskStatus.ACCEPTED:
            raise ValueError(
                "A Task cannot be constructed directly in ACCEPTED state; "
                "accept it through transition_task or load a persisted row "
                "with Task.rehydrate()."
            )
        return self

    @classmethod
    def rehydrate(cls, row: Mapping[str, Any] | str | bytes) -> Task:
        """Load a persisted Task row. Trusted path only.

        Accepts a mapping (database row) or its JSON encoding (what
        model_dump_json produces). The row is re-validated before anything is
        built: the status value must be a known TaskStatus, and every other
        field is checked through the normal validation path (with a
        non-ACCEPTED placeholder status, so the construction guard above does
        not fire). Only after that check passes is the instance built with the
        persisted status via model_construct. Callers must only pass rows that
        came from our own store; untrusted input must go through
        transition_task.
        """
        if isinstance(row, (str, bytes)):
            data: Mapping[str, Any] = json.loads(row)
        else:
            data = row

        status = TaskStatus(data.get("status", TaskStatus.CREATED))
        checked = cls.model_validate({**data, "status": TaskStatus.CREATED})
        fields = checked.model_dump()
        fields["status"] = status
        return cls.model_construct(**fields)
