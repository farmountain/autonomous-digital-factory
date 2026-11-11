# ADF-ADR-011: OpenTelemetry Observability

## Status
Accepted (Week 5)

## Context
Failures could not be traced across planner, verifier, approval, executor and provider.

## Decision
W3C traceparent propagation with a span tree exportable as JSON; metrics guard high-cardinality labels; logs carry correlation and are redacted.

## Alternatives
Vendor SDK first; unstructured logs only.

## Consequences
No OTLP exporter yet; collector pipeline is NOT TESTED. Call sites use a small contract so the SDK can replace the internals.

## Security impact
Tracer export redacts attributes so credentials cannot leave the process.

## Tests
tests/test_trace_propagation.py; tests/test_metrics.py; tests/test_log_redaction.py
