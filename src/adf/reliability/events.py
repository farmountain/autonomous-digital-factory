"""Structured operational events with correlation and redaction.

Events carry correlation identifiers so a failure can be traced from run to task
to attempt, and a fixed set of secret-bearing keys is redacted before anything
is written. Diagnostics are not authorization: an event never grants permission.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict, Field

SECRET_KEYS = frozenset(
    {
        "password",
        "token",
        "secret",
        "authorization",
        "api_key",
        "apikey",
        "private_key",
        "authentication_context",
        "signature",
    }
)

REDACTED = "[REDACTED]"


def correlation_id(run_id: str, task_id: str = "", attempt: int | None = None) -> str:
    parts = [run_id]
    if task_id:
        parts.append(task_id)
    if attempt is not None:
        parts.append(f"a{attempt}")
    return "/".join(parts)


def redact(payload: dict[str, Any]) -> dict[str, Any]:
    """Recursively replace values of secret-looking keys."""

    cleaned: dict[str, Any] = {}

    for key, value in payload.items():
        if key.lower() in SECRET_KEYS:
            cleaned[key] = REDACTED
        elif isinstance(value, dict):
            cleaned[key] = redact(value)
        elif isinstance(value, list):
            cleaned[key] = [
                redact(item) if isinstance(item, dict) else item for item in value
            ]
        else:
            cleaned[key] = value

    return cleaned


class Event(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    event: str
    correlation: str
    run_id: str
    task_id: str = ""
    attempt: int | None = None
    failure_class: str = ""
    decision: str = ""
    detail: str = ""
    fields: dict[str, Any] = Field(default_factory=dict)
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())

    def as_line(self) -> str:
        return json.dumps(self.model_dump(mode="json"), sort_keys=True)


class EventSink(Protocol):
    def emit(self, event: Event) -> None: ...


class JsonlSink:
    """Append-only JSONL sink. Refuses to rewrite or truncate the file."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def emit(self, event: Event) -> None:
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(event.as_line() + "\n")


class NullSink:
    def emit(self, event: Event) -> None:  # noqa: D401 - trivial no-op
        return None


def make_event(
    event: str,
    *,
    run_id: str,
    task_id: str = "",
    attempt: int | None = None,
    failure_class: str = "",
    decision: str = "",
    detail: str = "",
    fields: dict[str, Any] | None = None,
) -> Event:
    return Event(
        event=event,
        correlation=correlation_id(run_id, task_id, attempt),
        run_id=run_id,
        task_id=task_id,
        attempt=attempt,
        failure_class=failure_class,
        decision=decision,
        detail=detail,
        fields=redact(fields or {}),
    )
