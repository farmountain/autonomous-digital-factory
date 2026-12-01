"""W8-D4 — universal operations with explicit guards."""

from __future__ import annotations

import pytest

from adf.assets.models import (
    AssetIdentity,
    AssetOperation,
    AssetRecord,
    AssetRelationship,
    AssetType,
    Lifecycle,
    Relation,
)
from adf.assets.operations import OperationEngine, OperationRequest
from adf.assets.registry import Adapter, AssetRegistry

ALL = frozenset(AssetOperation)


def engine() -> OperationEngine:
    registry = AssetRegistry()
    registry.register(Adapter("api", AssetType.API, ALL, lambda record: True))
    return OperationEngine(registry)


def asset(lifecycle: Lifecycle = Lifecycle.DRAFT) -> AssetRecord:
    return AssetRecord(
        AssetIdentity("tenant-a", "a1", AssetType.API, "API", "1.0.0"),
        lifecycle=lifecycle,
    )


def request(operation, record, **kwargs) -> OperationRequest:
    return OperationRequest(
        operation=operation, asset=record, actor="agent-1", **kwargs
    )


def test_create_applies_on_a_draft_asset():
    record = asset()
    result = engine().apply(
        request(AssetOperation.CREATE, record, payload={"name": "x"})
    )
    assert result.applied is True
    assert record.metadata["created_by"] == "agent-1"


def test_compose_requires_two_composed_assets():
    record = asset(Lifecycle.ACTIVE)
    record.relate(
        AssetRelationship(record.identity.key, Relation.COMPOSES, "t/1@1.0.0")
    )
    result = engine().apply(request(AssetOperation.COMPOSE, record))
    assert result.applied is False
    record.relate(
        AssetRelationship(record.identity.key, Relation.COMPOSES, "t/2@1.0.0")
    )
    assert engine().apply(request(AssetOperation.COMPOSE, record)).applied is True


def test_execute_requires_verification_and_evidence():
    record = asset(Lifecycle.ACTIVE)
    engine_instance = engine()
    missing = engine_instance.apply(request(AssetOperation.EXECUTE, record))
    assert missing.applied is False and "verified" in missing.reasons[0]
    record.metadata["verified"] = True
    no_evidence = engine_instance.apply(request(AssetOperation.EXECUTE, record))
    assert no_evidence.applied is False and "evidence" in no_evidence.reasons[0]
    ok = engine_instance.apply(
        request(AssetOperation.EXECUTE, record, evidence_ref="ev-1")
    )
    assert ok.applied is True
    assert record.metadata["last_execution_evidence"] == "ev-1"


def test_negative_modify_on_draft_and_unauthorized_operation_are_denied():
    record = asset()
    result = engine().apply(request(AssetOperation.MODIFY, record, payload={"x": 1}))
    assert result.applied is False and "ACTIVE" in result.reasons[0]

    limited = AssetRegistry()
    limited.register(
        Adapter(
            "api", AssetType.API, frozenset({AssetOperation.CREATE}), lambda r: True
        )
    )
    denied = OperationEngine(limited).apply(request(AssetOperation.EXECUTE, record))
    assert denied.applied is False and "may not perform" in denied.reasons[0]


def test_negative_missing_actor_raises_and_log_records_every_attempt():
    engine_instance = engine()
    record = asset()
    with pytest.raises(ValueError, match="actor"):
        engine_instance.apply(OperationRequest(AssetOperation.CREATE, record, actor=""))
    engine_instance.apply(request(AssetOperation.CREATE, record, payload={"name": "x"}))
    engine_instance.apply(request(AssetOperation.MODIFY, record))
    assert [item.status for item in engine_instance.log] == ["APPLIED", "DENIED"]
