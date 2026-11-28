"""W6-D3 — memory taxonomy, promotion gate, retention of failed experience."""

from __future__ import annotations

import pytest

from adf.memory import (
    MemoryKind,
    MemoryRecord,
    MemoryStatus,
    MemoryStore,
    PromotionDenied,
    PromotionEvidence,
)


def episodic(**overrides) -> MemoryRecord:
    base = dict(
        memory_id="ep-1",
        kind=MemoryKind.EPISODIC,
        content="a DAG plan failed on a cycle; rerunning with a topo check fixed it",
        scope="tenant-a/project-1",
        source="run:run-1",
        evidence_refs=("ev-1",),
    )
    base.update(overrides)
    return MemoryRecord(**base)


def test_verified_evidence_promotes_in_scope_and_is_retrievable():
    store = MemoryStore()
    store.add(episodic())
    promoted = store.promote(
        "ep-1", (PromotionEvidence("ev-1", True, "tenant-a/project-1"),)
    )
    assert promoted.status is MemoryStatus.ACTIVE
    assert store.active(kind=MemoryKind.EPISODIC, scope="tenant-a/project-1")
    assert store.active(scope="tenant-b/project-9") == ()


def test_semantic_and_procedural_admission_rules():
    semantic = MemoryRecord(
        memory_id="sem-1",
        kind=MemoryKind.SEMANTIC,
        content="this API requires an idempotency key",
        scope="tenant-a",
        source="api-contract:v3",
        evidence_refs=("ev-2",),
    )
    procedural = MemoryRecord(
        memory_id="proc-1",
        kind=MemoryKind.PROCEDURAL,
        content="release the lock before retrying",
        scope="tenant-a",
        source="skill:lock-release",
        evidence_refs=("ev-3",),
        preconditions=("lock is held by this run",),
        verification=("lock is absent before the retry",),
    )
    store = MemoryStore()
    store.add(semantic)
    store.add(procedural)
    store.promote("sem-1", (PromotionEvidence("ev-2", True, "tenant-a"),))
    store.promote("proc-1", (PromotionEvidence("ev-3", True, "tenant-a"),))
    assert len(store.active(kind=MemoryKind.SEMANTIC)) == 1
    assert len(store.active(kind=MemoryKind.PROCEDURAL)) == 1


def test_deprecated_record_is_retained_but_not_retrieved():
    store = MemoryStore()
    store.add(episodic())
    store.promote("ep-1", (PromotionEvidence("ev-1", True, "tenant-a/project-1"),))
    store.deprecate("ep-1", reason="superseded by ep-2")
    assert store.get("ep-1").status is MemoryStatus.DEPRECATED
    assert store.active() == ()
    assert len(store.all()) == 1


def test_negative_unverified_evidence_cannot_promote():
    store = MemoryStore()
    store.add(episodic())
    with pytest.raises(PromotionDenied, match="unverified evidence"):
        store.promote("ep-1", (PromotionEvidence("ev-1", False, "tenant-a/project-1"),))
    assert store.get("ep-1").status is MemoryStatus.CANDIDATE


def test_negative_scope_mismatch_cannot_promote():
    store = MemoryStore()
    store.add(episodic())
    with pytest.raises(PromotionDenied, match="scope"):
        store.promote("ep-1", (PromotionEvidence("ev-1", True, "tenant-b/project-1"),))


def test_negative_admission_rules_reject_incomplete_memory():
    with pytest.raises(ValueError, match="cite evidence"):
        MemoryRecord(
            memory_id="ep-x",
            kind=MemoryKind.EPISODIC,
            content="c",
            scope="s",
        )
    with pytest.raises(ValueError, match="declare a source"):
        MemoryRecord(
            memory_id="sem-x",
            kind=MemoryKind.SEMANTIC,
            content="c",
            scope="s",
        )
    with pytest.raises(ValueError, match="preconditions and verification"):
        MemoryRecord(
            memory_id="proc-x",
            kind=MemoryKind.PROCEDURAL,
            content="c",
            scope="s",
            source="skill:x",
        )
