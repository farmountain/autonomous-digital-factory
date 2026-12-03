"""Gap closure — CF-03 spans reach a real OTLP collector.

Requires an otelcol-contrib process listening on ADF_OTLP_ENDPOINT (default
http://127.0.0.1:4318) with a file exporter at ADF_OTEL_FILE.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path

import pytest

from adf.ops.telemetry import OtlpHttpExporter

ENDPOINT = os.environ.get("ADF_OTLP_ENDPOINT", "http://127.0.0.1:4318")
OUT_FILE = Path(os.environ.get("ADF_OTEL_FILE", "/tmp/adf-otel-out.json"))


@pytest.fixture(scope="module")
def exporter() -> OtlpHttpExporter:
    if not os.environ.get("ADF_OTEL_FILE"):
        pytest.skip("ADF_OTEL_FILE not configured")
    candidate = OtlpHttpExporter(endpoint=ENDPOINT)
    if not candidate.emit("probe"):
        pytest.skip("no OTLP collector listening")
    return candidate


def test_span_is_accepted_and_lands_in_the_collector_file(exporter: OtlpHttpExporter):
    name = f"adf-gate-{uuid.uuid4().hex[:8]}"
    assert exporter.emit(name, {"tenant": "tenant-a", "task": "CF-03"}) is True

    deadline = time.time() + 5
    text = ""
    while time.time() < deadline:
        if OUT_FILE.is_file():
            text = OUT_FILE.read_text(encoding="utf-8", errors="replace")
            if name in text:
                break
        time.sleep(0.1)
    assert OUT_FILE.is_file(), "collector did not write its exporter file"
    assert name in text
    record = json.loads(text.strip().splitlines()[-1])
    assert record


def test_negative_unreachable_collector_returns_false():
    assert (
        OtlpHttpExporter(endpoint="http://127.0.0.1:6554", timeout=0.3).emit("x")
        is False
    )
