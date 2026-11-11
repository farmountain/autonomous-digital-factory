"""Trace and span identifiers, W3C trace-context propagation.

No OpenTelemetry dependency: the data model is deliberately small and exportable
to OTLP JSON, so instrumentation can be swapped for the SDK without changing
call sites. High-cardinality identifiers stay out of metric labels; they belong
in spans and structured logs.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field


def new_id(rng: secrets.SystemRandom | None = None) -> str:
    generator = rng or secrets.SystemRandom()
    return "".join(generator.choice("0123456789abcdef") for _ in range(32))


def new_span_id(rng: secrets.SystemRandom | None = None) -> str:
    generator = rng or secrets.SystemRandom()
    return "".join(generator.choice("0123456789abcdef") for _ in range(16))


@dataclass(frozen=True)
class TraceContext:
    trace_id: str
    span_id: str
    sampled: bool = True

    def __post_init__(self) -> None:
        if len(self.trace_id) != 32 or any(
            c not in "0123456789abcdef" for c in self.trace_id
        ):
            raise ValueError("trace_id must be 32 lowercase hex characters.")
        if len(self.span_id) != 16 or any(
            c not in "0123456789abcdef" for c in self.span_id
        ):
            raise ValueError("span_id must be 16 lowercase hex characters.")

    def traceparent(self) -> str:
        flags = "01" if self.sampled else "00"
        return f"00-{self.trace_id}-{self.span_id}-{flags}"

    @classmethod
    def parse(cls, header: str) -> TraceContext:
        parts = header.strip().split("-")
        if len(parts) != 4 or parts[0] != "00":
            raise ValueError("invalid traceparent header.")
        return cls(
            trace_id=parts[1],
            span_id=parts[2],
            sampled=parts[3] == "01",
        )


@dataclass(frozen=True)
class Correlation:
    """Operational correlation fields. Never used as metric labels."""

    workflow_id: str = ""
    task_id: str = ""
    execution_id: str = ""
    agent_id: str = ""
    tenant_id: str = ""
    environment: str = "local"
    plan_digest: str = ""

    def as_attributes(self) -> dict[str, str]:
        return {
            key: value
            for key, value in {
                "adf.workflow_id": self.workflow_id,
                "adf.task_id": self.task_id,
                "adf.execution_id": self.execution_id,
                "adf.agent_id": self.agent_id,
                "adf.tenant_id": self.tenant_id,
                "adf.environment": self.environment,
                "adf.plan_digest": self.plan_digest,
            }.items()
            if value
        }


@dataclass
class Span:
    name: str
    trace_id: str
    span_id: str
    parent_id: str = ""
    attributes: dict[str, object] = field(default_factory=dict)
    status: str = "UNSET"
    events: list[dict] = field(default_factory=list)
    children: list[Span] = field(default_factory=list)

    def set(self, key: str, value: object) -> Span:
        self.attributes[key] = value
        return self

    def add_event(self, name: str, **fields: object) -> Span:
        self.events.append({"name": name, **fields})
        return self

    def end(self, status: str = "OK") -> Span:
        self.status = status
        return self

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "trace_id": self.trace_id,
            "span_id": self.span_id,
            "parent_span_id": self.parent_id,
            "attributes": dict(sorted(self.attributes.items())),
            "status": self.status,
            "events": self.events,
            "children": [child.to_dict() for child in self.children],
        }
