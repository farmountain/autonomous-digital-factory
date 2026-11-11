"""In-process tracer with explicit parent/child relationships.

The tracer keeps the span tree so a workflow trace can be asserted in tests and
exported as JSON. Context crosses a process boundary through `traceparent`; the
receiving side starts a child span with the propagated trace id.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from adf.observability.correlation import Span, TraceContext, new_id, new_span_id


class Tracer:
    def __init__(self, service: str, *, trace_id: str | None = None) -> None:
        self.service = service
        self.trace_id = trace_id or new_id()
        self.root: Span | None = None
        self._stack: list[Span] = []

    def current(self) -> Span | None:
        return self._stack[-1] if self._stack else None

    @contextmanager
    def span(self, name: str, **attributes: object) -> Iterator[Span]:
        parent = self.current()
        span = Span(
            name=name,
            trace_id=self.trace_id,
            span_id=new_span_id(),
            parent_id=parent.span_id if parent else "",
            attributes={"service.name": self.service, **attributes},
        )

        if parent is None and self.root is None:
            self.root = span
        elif parent is not None:
            parent.children.append(span)

        self._stack.append(span)

        try:
            yield span
        except Exception as error:
            span.end("ERROR")
            span.add_event("exception", type=type(error).__name__, message=str(error))
            raise
        else:
            if span.status == "UNSET":
                span.end("OK")
        finally:
            self._stack.pop()

    def context(self) -> TraceContext:
        span = self.current()
        return TraceContext(
            trace_id=self.trace_id,
            span_id=span.span_id if span else new_span_id(),
        )

    def export(self) -> dict:
        from adf.observability.redaction import redact_event

        return redact_event(
            {
                "service": self.service,
                "trace_id": self.trace_id,
                "root": self.root.to_dict() if self.root else None,
            }
        )


def child_tracer(service: str, traceparent: str) -> tuple[Tracer, TraceContext]:
    """Continue a trace across a boundary using the W3C header."""

    incoming = TraceContext.parse(traceparent)
    tracer = Tracer(service, trace_id=incoming.trace_id)
    return tracer, incoming


def traceparent_from_context(context: TraceContext) -> str:
    return context.traceparent()
