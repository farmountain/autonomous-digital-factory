# W5-D2 — OpenTelemetry observability

Date: 2026-11-11
Baseline: `100dec2` (W5-D1)
Evidence: `evidence/week5/traces/workflow.json`, `metrics.prom`

## What was added

    src/adf/observability/correlation.py  trace/span ids, W3C traceparent, correlation fields
    src/adf/observability/tracing.py      span tree, context manager, redacted export
    src/adf/observability/metrics.py      counter/gauge/histogram + cardinality guard + render
    src/adf/observability/logging.py      structured JSONL logs with correlation
    src/adf/observability/redaction.py    key redaction + credential pattern scrubbing
    config/observability/otel-collector.yaml  receiver, memory limiter, attribute redaction
    config/observability/alerts.yaml     two alerts with owner/runbook/response
    scripts/week5_trace_demo.py          produces the committed trace and metrics snapshot

No OpenTelemetry SDK dependency was added. The data model is small and
exportable; `Tracer.export()` emits a JSON tree that maps onto OTLP spans, and
`traceparent` propagation is W3C-compatible, so a collector can accept the same
context once the SDK is introduced. This is a deliberate trade: one less
dependency and a fully testable trace tree, at the cost of not shipping a real
exporter yet (stated as NOT DONE).

## Trace shape (committed evidence)

    workflow (OK)  attributes: adf.workflow_id, adf.plan_digest, adf.environment,
                   service.name, workflow.phase=DONE, workflow.tasks=4
     ├── planning
     ├── verification          plan.accepted=true
     ├── approval              approval.authorized=true
     ├── execution
     │    └── external.effect × 4 (task_id per effect)
     └── final_verification

Height, ordering and parent ids are asserted in `tests/test_trace_propagation.py`;
the committed JSON is produced by invoking the same five node functions the graph
wires together. It is labelled a direct node invocation, not a LangGraph run.

## Cardinality rule

Prometheus labels reject `workflow_id`, `task_id`, `execution_id`, `tenant_id`,
`user_id`, `trace_id`, `span_id`, `plan_digest`, `agent_id` at record time. Those
identifiers stay in spans and logs. A test asserts the rejection for five of
them; adding a new identifier to metrics requires deleting that guard, which is
visible in review.

## Redaction

- Key redaction reuses `adf.reliability.events.SECRET_KEYS`, so there is one
  definition of a secret-bearing key in the codebase.
- Free text is scrubbed for `sk-…`, `gh[pousr]_…`, `Bearer …`,
  `password=…` and `AKIA…` patterns, which key-based redaction cannot catch.
- `Tracer.export()` redacts attributes, so a span that accidentally captures an
  Authorization header does not serialise it.
- A test proves the test credential does not appear in the exported trace.

## Acceptance criteria

| Criterion | Test | Verdict |
|---|---|---|
| Parent/child relationships survive boundaries | `test_span_hierarchy_records_parent_and_children`, `test_context_continues_across_a_service_boundary` | PASS |
| One workflow traced end to end | committed `workflow.json` + demo script | PASS |
| Failed tool calls visible | `test_error_span_records_exception_and_propagates` | PASS |
| Secret cannot appear in telemetry | `test_span_attributes_never_serialise_a_secret`, `test_redact_event_scrubs_embedded_secrets_in_messages` | PASS |
| High-cardinality labels rejected | `test_high_cardinality_labels_are_rejected` (5 parametrised keys) | PASS |
| Metrics render in Prometheus format | `test_counter_increments_and_renders_prometheus_text`, `test_histogram_buckets_are_cumulative` | PASS |
| Alerts carry owner, runbook, response time | `config/observability/alerts.yaml` + Day 1 alert test | PASS |
| 100% statement/branch on `adf.observability` | `pytest --cov=adf.observability --cov-branch` | PASS (260 stmts, 46 branches) |
| Real OTLP export to a collector | not implemented | NOT DONE |
| Dashboards rendered in Grafana | not implemented | NOT DONE |

## Not done / next

1. No OTLP exporter: `export()` returns JSON; wiring `opentelemetry-sdk` is a
   later increment and must not change the span tree contract.
2. No collector running in CI: the config is validated by review, not by a live
   pipeline.
3. Dashboards are described, not provisioned.
4. Log sink is synchronous, same limitation as Day 1 events.

## Gate status (G2)

G2 Observability: PASS for in-process tracing, propagation, metrics and
redaction; NOT TESTED for a multi-service collector pipeline. Recorded as such
in the final assessment rather than upgraded to PASS by prose.
