"""Gap closure — W6-G9 against a real HipCortex process.

Set HIPCORTEX_URL (default http://127.0.0.1:3030) with a running HipCortex
binary. The test is skipped only when no server answers at all.
"""

from __future__ import annotations

import os
import uuid

import pytest

from adf.memory.hipcortex_http import HipCortexClient, HipCortexUnavailable

URL = os.environ.get("HIPCORTEX_URL", "http://127.0.0.1:3030")


@pytest.fixture(scope="module")
def client() -> HipCortexClient:
    candidate = HipCortexClient(URL)
    try:
        candidate.health()
    except HipCortexUnavailable:
        pytest.skip("no HipCortex server listening")
    return candidate


def test_health_reports_a_real_service(client: HipCortexClient):
    health = client.health()
    assert health["service"] == "hipcortex"
    assert health["status"] == "ok"


def test_memory_round_trip_and_actor_scoping(client: HipCortexClient):
    actor = f"adf-{uuid.uuid4().hex[:8]}"
    added = client.add_memory(
        actor=actor,
        action="recorded",
        target="invoice INV-1 matched",
        metadata={"tenant": "tenant-a", "kind": "verification"},
    )
    assert added
    records = client.query(actor=actor)
    assert records, "the server must return the record just written"
    assert any("INV-1" in str(record) for record in records)
    assert client.query(actor=f"{actor}-other") == []


def test_negative_unreachable_server_raises():
    client = HipCortexClient("http://127.0.0.1:6553", timeout=0.5)
    with pytest.raises(HipCortexUnavailable):
        client.health()
