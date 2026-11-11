"""Trace propagation and hierarchy (Week 5 Day 2)."""

import pytest

from adf.observability.correlation import TraceContext, new_id, new_span_id
from adf.observability.tracing import Tracer, child_tracer


def test_span_hierarchy_records_parent_and_children():
    tracer = Tracer("control-plane")

    with tracer.span("workflow") as root:
        with tracer.span("planning") as planning:
            with tracer.span("llm.request") as call:
                call.set("model", "deepseek-flash")
            with tracer.span("plan.verify"):
                pass
        with tracer.span("approval"):
            pass

    export = tracer.export()

    assert export["root"]["name"] == "workflow"
    assert [child["name"] for child in export["root"]["children"]] == [
        "planning",
        "approval",
    ]
    assert planning.children[0].name == "llm.request"
    assert call.attributes["service.name"] == "control-plane"
    assert root.status == "OK"


def test_error_span_records_exception_and_propagates():
    tracer = Tracer("worker")

    with pytest.raises(RuntimeError):
        with tracer.span("mcp.call") as span:
            raise RuntimeError("mcp down")

    assert span.status == "ERROR"
    assert span.events[0]["type"] == "RuntimeError"
    assert "mcp down" in span.events[0]["message"]


def test_traceparent_round_trip():
    context = TraceContext(new_id(), new_span_id())

    parsed = TraceContext.parse(context.traceparent())

    assert parsed.trace_id == context.trace_id
    assert parsed.span_id == context.span_id
    assert parsed.sampled is True


@pytest.mark.parametrize(
    "header",
    ["", "00-abc-def-01", "01-" + "a" * 32 + "-" + "b" * 16 + "-01"],
)
def test_invalid_traceparent_is_rejected(header):
    with pytest.raises(ValueError):
        TraceContext.parse(header)


def test_span_id_must_be_hex():
    with pytest.raises(ValueError):
        TraceContext("a" * 32, "z" * 16)


def test_context_continues_across_a_service_boundary():
    producer = Tracer("control-plane")

    with producer.span("workflow"):
        parent_context = producer.context()
        header = parent_context.traceparent()

    consumer, incoming = child_tracer("execution-worker", header)

    with consumer.span("worker.task"):
        pass

    assert consumer.trace_id == parent_context.trace_id
    assert incoming.span_id == parent_context.span_id
    assert consumer.export()["root"]["parent_span_id"] == ""


def test_correlation_attributes_omit_empty_fields():
    from adf.observability.correlation import Correlation

    attributes = Correlation(
        workflow_id="R1", task_id="T1", environment="test"
    ).as_attributes()

    assert attributes == {
        "adf.workflow_id": "R1",
        "adf.task_id": "T1",
        "adf.environment": "test",
    }


def test_second_top_level_span_is_not_attached_to_the_first_root():
    tracer = Tracer("worker")
    with tracer.span("first"):
        pass
    with tracer.span("second"):
        pass

    assert tracer.export()["root"]["name"] == "first"
    assert tracer.export()["root"]["children"] == []


def test_span_ended_explicitly_keeps_its_status():
    tracer = Tracer("worker")
    with tracer.span("call") as span:
        span.end("ERROR")

    assert span.status == "ERROR"


def test_traceparent_from_context_matches_the_context():
    from adf.observability.tracing import traceparent_from_context

    context = TraceContext(new_id(), new_span_id())

    assert traceparent_from_context(context) == context.traceparent()
