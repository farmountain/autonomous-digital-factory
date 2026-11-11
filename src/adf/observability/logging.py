"""Structured logging with correlation and redaction.

Log records are operational diagnostics. They carry the correlation identifiers
needed to join them with a trace, and they are redacted before serialisation.
They are not audit records: the audit plane has its own append-only chain.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from adf.observability.correlation import Correlation
from adf.observability.redaction import redact_event


@dataclass
class JsonlLogSink:
    path: Path

    def __post_init__(self) -> None:
        self.path = Path(self.path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, record: dict) -> None:
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True) + "\n")


@dataclass
class Logger:
    service: str
    correlation: Correlation = field(default_factory=Correlation)
    sink: JsonlLogSink | None = None

    def record(self, level: str, message: str, **fields: object) -> dict:
        payload = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": level,
            "service": self.service,
            "message": message,
            "correlation": self.correlation.as_attributes(),
            **fields,
        }
        record = redact_event(payload)
        if self.sink is not None:
            self.sink.write(record)
        return record

    def info(self, message: str, **fields: object) -> dict:
        return self.record("INFO", message, **fields)

    def error(self, message: str, **fields: object) -> dict:
        return self.record("ERROR", message, **fields)
