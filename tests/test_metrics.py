"""Metrics and cardinality guard (Week 5 Day 2)."""

import pytest

from adf.observability.metrics import Counter, Gauge, Histogram, Registry


def test_counter_increments_and_renders_prometheus_text():
    counter = Counter("adf_tool_calls_total", "tool invocations")
    counter.inc(outcome="ok")
    counter.inc(2.0, outcome="ok")
    counter.inc(outcome="error")

    rendered = "\n".join(counter.render())

    assert counter.value(outcome="ok") == 3.0
    assert 'adf_tool_calls_total{outcome="ok"} 3' in rendered
    assert 'adf_tool_calls_total{outcome="error"} 1' in rendered
    assert "# TYPE adf_tool_calls_total counter" in rendered


def test_counter_cannot_decrease():
    with pytest.raises(ValueError, match="cannot decrease"):
        Counter("x").inc(-1)


@pytest.mark.parametrize(
    "labels",
    [
        {"workflow_id": "R1"},
        {"task_id": "T1"},
        {"tenant_id": "acme"},
        {"trace_id": "a" * 32},
        {"plan_digest": "d"},
    ],
)
def test_high_cardinality_labels_are_rejected(labels):
    with pytest.raises(ValueError, match="high-cardinality"):
        Counter("adf_x_total").inc(**labels)


def test_gauge_sets_last_value():
    gauge = Gauge("adf_error_budget_remaining_ratio", "remaining")
    gauge.set(0.4, sli="workflow_completion")
    gauge.set(0.0, sli="workflow_completion")

    assert gauge.value(sli="workflow_completion") == 0.0
    assert gauge.value(sli="other") is None
    assert 'adf_error_budget_remaining_ratio{sli="workflow_completion"} 0' in "\n".join(
        gauge.render()
    )


def test_histogram_buckets_are_cumulative():
    histogram = Histogram("adf_effect_latency_seconds", buckets=(0.1, 1.0, 5.0))
    histogram.observe(0.05, provider="sqlite")
    histogram.observe(0.5, provider="sqlite")
    histogram.observe(9.0, provider="sqlite")

    rendered = "\n".join(histogram.render())

    assert 'adf_effect_latency_seconds_bucket{provider="sqlite",le="0.1"} 1' in rendered
    assert 'adf_effect_latency_seconds_bucket{provider="sqlite",le="1"} 2' in rendered
    assert 'adf_effect_latency_seconds_bucket{provider="sqlite",le="5"} 2' in rendered
    assert (
        'adf_effect_latency_seconds_bucket{provider="sqlite",le="+Inf"} 3' in rendered
    )
    assert "adf_effect_latency_seconds_count" in rendered


def test_histogram_validation():
    with pytest.raises(ValueError, match="sorted"):
        Histogram("x", buckets=(1.0, 0.1))
    with pytest.raises(ValueError, match="positive"):
        Histogram("x", buckets=(0.0, 1.0))


def test_histogram_rejects_high_cardinality_labels():
    with pytest.raises(ValueError):
        Histogram("x").observe(1.0, workflow_id="R1")


def test_registry_renders_every_metric():
    registry = Registry()
    registry.register(Counter("adf_a_total")).inc()
    registry.register(Gauge("adf_b")).set(2)

    text = registry.render()

    assert "adf_a_total" in text
    assert "adf_b" in text
    assert text.endswith("\n")
