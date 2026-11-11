"""Week 5 observability: tracing, metrics, structured logs, redaction."""

from adf.observability.correlation import (
    Correlation,
    Span,
    TraceContext,
    new_id,
    new_span_id,
)
from adf.observability.logging import JsonlLogSink, Logger
from adf.observability.metrics import Counter, Gauge, Histogram, Registry
from adf.observability.redaction import (
    contains_secret,
    redact_attributes,
    redact_event,
    scrub_text,
)
from adf.observability.tracing import Tracer, child_tracer, traceparent_from_context

__all__ = [
    "Correlation",
    "Counter",
    "Gauge",
    "Histogram",
    "JsonlLogSink",
    "Logger",
    "Registry",
    "Span",
    "TraceContext",
    "Tracer",
    "child_tracer",
    "contains_secret",
    "new_id",
    "new_span_id",
    "redact_attributes",
    "redact_event",
    "scrub_text",
    "traceparent_from_context",
]
