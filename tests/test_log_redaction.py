"""Redaction proves secrets do not reach logs or telemetry (Week 5 Day 2)."""

import json

from adf.observability.correlation import Correlation
from adf.observability.logging import JsonlLogSink, Logger
from adf.observability.redaction import (
    contains_secret,
    redact_attributes,
    redact_event,
    scrub_text,
)
from adf.observability.tracing import Tracer


def test_attributes_with_secret_keys_are_redacted():
    cleaned = redact_attributes(
        {"token": "abc", "nested": {"api_key": "k"}, "endpoint": "local"}
    )

    assert cleaned == {
        "token": "[REDACTED]",
        "nested": {"api_key": "[REDACTED]"},
        "endpoint": "local",
    }


def test_credentials_in_free_text_are_scrubbed():
    text = "using sk-abcdefghijklmnop1234 and ghp_abcdefghijklmnopqrstuvwx"

    scrubbed = scrub_text(text)

    assert "sk-" not in scrubbed
    assert "ghp_" not in scrubbed
    assert scrubbed.count("[REDACTED]") == 2


def test_pattern_detection_covers_bearer_and_password_and_aws():
    assert contains_secret("Authorization: Bearer abcdefghijklmnop")
    assert contains_secret("password=hunter2")
    assert contains_secret("AKIAIOSFODNN7EXAMPLE")
    assert not contains_secret("nothing sensitive here")


def test_redact_event_scrubs_embedded_secrets_in_messages():
    event = redact_event(
        {
            "message": "call failed with Bearer abcdefghijklmnopqrst",
            "fields": {"token": "x", "note": "sk-abcdefghijklmnop1234"},
        }
    )

    assert event["fields"]["token"] == "[REDACTED]"
    assert "abcdefghijklmnop1234" not in json.dumps(event)


def test_span_attributes_never_serialise_a_secret():
    tracer = Tracer("worker")
    with tracer.span("provider.call") as span:
        span.set("authorization", "Bearer abcdefghijklmnopqrst")

    exported = json.dumps(tracer.export())

    assert "abcdefghijklmnopqrst" not in exported
    assert "[REDACTED]" in exported


def test_logger_writes_redacted_jsonl_with_correlation(tmp_path):
    path = tmp_path / "adf.jsonl"
    logger = Logger(
        "control-plane",
        correlation=Correlation(workflow_id="R1", task_id="T1", environment="test"),
        sink=JsonlLogSink(path),
    )

    record = logger.error("provider failed", token="super-secret", detail="boom")

    written = json.loads(path.read_text().splitlines()[0])
    assert record["correlation"]["adf.workflow_id"] == "R1"
    assert written["fields" if "fields" in written else "token"] == "[REDACTED]"
    assert "super-secret" not in path.read_text()


def test_logger_without_sink_still_redacts():
    logger = Logger("worker")

    record = logger.info("hello", password="hunter2")

    assert record["password"] == "[REDACTED]"
    assert record["level"] == "INFO"


def test_redact_event_walks_lists():
    event = redact_event(
        {"items": ["sk-abcdefghijklmnop1234", {"token": "t"}], "count": 3}
    )

    assert event["items"][0] == "[REDACTED]"
    assert event["items"][1]["token"] == "[REDACTED]"
    assert event["count"] == 3
