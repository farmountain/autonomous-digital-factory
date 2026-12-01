"""W8-D3 — asset type registry and adapter permission boundary."""

from __future__ import annotations

import pytest

from adf.assets.models import AssetIdentity, AssetOperation, AssetRecord, AssetType
from adf.assets.registry import Adapter, AssetRegistry


def adapter(asset_type=AssetType.API, adapter_id="api-adapter", ops=None) -> Adapter:
    return Adapter(
        adapter_id=adapter_id,
        asset_type=asset_type,
        allowed_operations=frozenset(
            ops or {AssetOperation.CREATE, AssetOperation.EXECUTE}
        ),
        verifier=lambda record: record.lifecycle.value != "RETIRED",
    )


def test_register_and_authorize_declared_operations():
    registry = AssetRegistry()
    registry.register(adapter())
    registry.register(adapter(AssetType.DATA_PIPELINE, "pipe-adapter"))
    assert registry.types() == (AssetType.API, AssetType.DATA_PIPELINE)
    assert (
        registry.authorize(AssetType.API, AssetOperation.CREATE).adapter_id
        == "api-adapter"
    )


def test_adapter_verifier_runs_against_a_record():
    registry = AssetRegistry()
    registry.register(adapter())
    record = AssetRecord(AssetIdentity("tenant-a", "a1", AssetType.API, "API", "1.0.0"))
    assert registry.get(AssetType.API).verify(record) is True


def test_negative_undeclared_operation_is_denied():
    registry = AssetRegistry()
    registry.register(adapter())
    with pytest.raises(PermissionError, match="may not perform"):
        registry.authorize(AssetType.API, AssetOperation.COMPOSE)


def test_negative_duplicate_type_or_id_is_rejected():
    registry = AssetRegistry()
    registry.register(adapter())
    with pytest.raises(ValueError, match="already has an adapter"):
        registry.register(adapter(adapter_id="second"))
    registry = AssetRegistry()
    registry.register(adapter())
    with pytest.raises(ValueError, match="already registered"):
        registry.register(adapter(AssetType.AGENT, "api-adapter"))


def test_negative_unknown_type_and_empty_operations_are_rejected():
    registry = AssetRegistry()
    with pytest.raises(ValueError, match="no adapter"):
        registry.get(AssetType.MODEL)
    with pytest.raises(ValueError, match="at least one operation"):
        Adapter("x", AssetType.MODEL, frozenset(), lambda record: True)
