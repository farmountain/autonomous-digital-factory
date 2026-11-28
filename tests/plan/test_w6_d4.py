"""W6-D4 — Memory Contract and adapter surface (local reference backend)."""

from __future__ import annotations

import pytest

from adf.memory.contract import MemoryQuery, record_digest
from adf.memory.hipcortex import (
    EXTERNAL_HIPCORTEX_VALIDATED,
    HipCortexAdapter,
    local_reference_adapter,
)
from adf.memory.models import MemoryKind, MemoryRecord, MemoryStore, PromotionEvidence


def record(memory_id: str = "ep-1", scope: str = "tenant-a") -> MemoryRecord:
    return MemoryRecord(
        memory_id=memory_id,
        kind=MemoryKind.EPISODIC,
        content="a cycle in the DAG was fixed by adding a topological check",
        scope=scope,
        source="run:1",
        evidence_refs=("ev-1",),
    )


def test_round_trip_preserves_record_and_digest():
    adapter = local_reference_adapter()
    published = adapter.publish(record())
    fetched = adapter.fetch("ep-1")
    assert fetched is not None
    assert fetched.digest == published.digest == record_digest(record())
    assert fetched.record.evidence_refs == ("ev-1",)


def test_structured_filter_runs_before_lexical_filter():
    adapter = local_reference_adapter()
    adapter.publish(record("ep-1"))
    adapter.publish(record("ep-2"))
    adapter.publish(
        MemoryRecord(
            memory_id="sem-1",
            kind=MemoryKind.SEMANTIC,
            content="topological checks are required for DAG plans",
            scope="tenant-a",
            source="doc:planning",
        )
    )
    hits = adapter.retrieve(
        MemoryQuery(scope="tenant-a", kind=MemoryKind.SEMANTIC, contains="topological")
    )
    assert [hit.record.memory_id for hit in hits] == ["sem-1"]
    assert adapter.retrieve(MemoryQuery(scope="tenant-a", contains="cycle")) != ()


def test_import_into_store_then_promote_and_republish():
    adapter = local_reference_adapter()
    adapter.publish(record())
    store = MemoryStore()
    imported = adapter.import_into(store, "ep-1")
    assert imported.evidence_refs == ("ev-1",)
    adapter.promote_remote(
        store, "ep-1", (PromotionEvidence("ev-1", True, "tenant-a"),)
    )
    assert store.active()[0].memory_id == "ep-1"
    assert adapter.fetch("ep-1").record.evidence_refs == ("ev-1",)


def test_negative_cross_scope_query_returns_nothing():
    adapter = local_reference_adapter()
    adapter.publish(record("ep-1", scope="tenant-a"))
    assert adapter.retrieve(MemoryQuery(scope="tenant-b")) == ()


def test_negative_query_without_scope_is_rejected():
    with pytest.raises(ValueError, match="scope is required"):
        MemoryQuery(scope="")


def test_negative_backend_with_unbound_digest_is_rejected():
    class TamperingBackend:
        def put(self, item):  # noqa: ANN001
            return type("Hit", (), {"record": item, "digest": "0" * 32})()

        def get(self, memory_id):  # noqa: ANN001
            return None

        def query(self, query):  # noqa: ANN001
            return ()

        def digest(self):
            return ""

    with pytest.raises(ValueError, match="does not bind"):
        HipCortexAdapter(backend=TamperingBackend()).publish(record())


def test_external_hipcortex_is_not_claimed_as_validated():
    assert EXTERNAL_HIPCORTEX_VALIDATED is False
