"""Cancellation and structured events (Week 5)."""

import json

import pytest
from pydantic import ValidationError

from adf.reliability.cancellation import CancellationToken, CancelledError, Deadline
from adf.reliability.events import (
    Event,
    JsonlSink,
    NullSink,
    correlation_id,
    make_event,
    redact,
)


def test_token_is_sticky_and_keeps_its_reason():
    token = CancellationToken()

    assert token.cancelled is False
    token.cancel("operator stop")
    token.cancel("second reason")

    assert token.cancelled is True
    assert token.reason == "operator stop"


def test_raise_if_cancelled():
    token = CancellationToken()
    token.raise_if_cancelled()

    token.cancel("stop")

    with pytest.raises(CancelledError, match="stop"):
        token.raise_if_cancelled()


def test_deadline_remaining_and_expiry():
    deadline = Deadline(expires_at=100.0)

    assert deadline.remaining(now=40.0) == 60.0
    assert deadline.remaining(now=140.0) == 0.0
    assert deadline.expired(now=100.0)
    assert not deadline.expired(now=99.9)


def test_deadline_check_raises():
    deadline = Deadline(expires_at=5.0)

    with pytest.raises(TimeoutError):
        deadline.check(now=5.0)


def test_correlation_id_shapes():
    assert correlation_id("R1") == "R1"
    assert correlation_id("R1", "T1") == "R1/T1"
    assert correlation_id("R1", "T1", 2) == "R1/T1/a2"


def test_redact_is_recursive_and_case_insensitive():
    payload = {
        "token": "abc",
        "Authorization": "Bearer x",
        "nested": {"api_key": "k", "ok": "visible"},
        "items": [{"password": "p"}, {"ok": 1}],
    }

    cleaned = redact(payload)

    assert cleaned["token"] == "[REDACTED]"
    assert cleaned["Authorization"] == "[REDACTED]"
    assert cleaned["nested"] == {"api_key": "[REDACTED]", "ok": "visible"}
    assert cleaned["items"][0] == {"password": "[REDACTED]"}
    assert cleaned["items"][1] == {"ok": 1}


def test_event_is_frozen_and_forbids_extra_fields():
    event = make_event("task.started", run_id="R1", task_id="T1", attempt=1)

    with pytest.raises(ValidationError):
        event.detail = "changed"
    with pytest.raises(ValidationError):
        Event(event="x", correlation="c", run_id="r", unknown="y")


def test_make_event_redacts_secret_fields():
    event = make_event(
        "provider.call",
        run_id="R1",
        task_id="T1",
        attempt=1,
        failure_class="TIMEOUT",
        decision="RECONCILE",
        fields={"token": "super-secret", "endpoint": "http://local"},
    )

    assert event.fields["token"] == "[REDACTED]"
    assert event.fields["endpoint"] == "http://local"
    assert "super-secret" not in event.as_line()
    assert event.correlation == "R1/T1/a1"


def test_jsonl_sink_appends_and_keeps_order(tmp_path):
    path = tmp_path / "events.jsonl"
    sink = JsonlSink(path)

    sink.emit(make_event("a", run_id="R1"))
    sink.emit(make_event("b", run_id="R1"))

    lines = path.read_text().splitlines()
    assert [json.loads(line)["event"] for line in lines] == ["a", "b"]
    assert json.loads(lines[0])["run_id"] == "R1"


def test_null_sink_accepts_events():
    NullSink().emit(make_event("a", run_id="R1"))


def test_deadline_check_passes_before_expiry():
    Deadline(expires_at=10.0).check(now=9.0)
