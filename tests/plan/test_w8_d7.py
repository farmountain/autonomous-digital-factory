"""W8-D7 — multi-asset expense platform capstone."""

from __future__ import annotations

import pytest

from adf.assets.factory import AssetSpec, MultiAssetFactory
from adf.assets.models import AssetOperation, AssetType
from adf.assets.registry import Adapter, AssetRegistry
from adf.assets.verification import VerificationMatrix


def factory() -> MultiAssetFactory:
    registry = AssetRegistry()
    for asset_type, adapter_id in (
        (AssetType.API, "api"),
        (AssetType.DATA_PIPELINE, "pipeline"),
        (AssetType.AGENT, "agent"),
        (AssetType.KNOWLEDGE_BASE, "kb"),
    ):
        registry.register(
            Adapter(adapter_id, asset_type, frozenset(AssetOperation), lambda r: True)
        )
    matrix = VerificationMatrix()
    for asset_type in (
        AssetType.API,
        AssetType.DATA_PIPELINE,
        AssetType.AGENT,
        AssetType.KNOWLEDGE_BASE,
    ):
        matrix.register(asset_type, "independent", lambda record: (True, ()))
    matrix.register(AssetType.API, "agent-1", lambda record: (True, ()))
    return MultiAssetFactory(registry, matrix)


def build(factory_instance: MultiAssetFactory):
    api = factory_instance.create(
        AssetSpec(
            "tenant-a", "expense-api", AssetType.API, "Expense API", "1.0.0", "agent-1"
        )
    )
    pipeline = factory_instance.create(
        AssetSpec(
            "tenant-a",
            "expense-pipe",
            AssetType.DATA_PIPELINE,
            "Expense Pipeline",
            "1.0.0",
            "agent-1",
        )
    )
    kb = factory_instance.create(
        AssetSpec(
            "tenant-a",
            "policy-kb",
            AssetType.KNOWLEDGE_BASE,
            "Policy KB",
            "1.0.0",
            "agent-1",
        )
    )
    agent = factory_instance.create(
        AssetSpec(
            "tenant-a",
            "expense-agent",
            AssetType.AGENT,
            "Expense Agent",
            "1.0.0",
            "agent-1",
        )
    )
    factory_instance.depend(pipeline, api)
    factory_instance.depend(agent, pipeline)
    factory_instance.compose(agent, (api, kb))
    return api, pipeline, kb, agent


def test_capstone_releases_a_manifest_of_four_verified_assets():
    instance = factory()
    assets = build(instance)
    verifiers = {asset.identity.key: "independent" for asset in assets}
    manifest = instance.release(list(assets), verifiers)
    assert len(manifest.entries) == 4
    assert all(len(entry.asset_digest) == 64 for entry in manifest.entries)
    assert len(manifest.digest) == 64
    assert instance.graph.resolve(assets[3].identity.key)[0] == assets[0].identity.key


def test_negative_unverified_or_self_verified_asset_blocks_release():
    instance = factory()
    assets = build(instance)
    verifiers = {asset.identity.key: "independent" for asset in assets}
    verifiers[assets[0].identity.key] = "agent-1"
    with pytest.raises(ValueError, match="not verified"):
        instance.release(list(assets), verifiers)


def test_negative_cyclic_dependency_and_small_composition_are_rejected():
    instance = factory()
    api, pipeline, _, _ = build(instance)
    with pytest.raises(ValueError, match="cycle"):
        instance.depend(api, pipeline)
    with pytest.raises(ValueError, match="at least two parts"):
        instance.compose(api, (pipeline,))


def test_negative_creating_an_unregistered_type_is_denied():
    instance = factory()
    with pytest.raises(ValueError, match="no adapter"):
        instance.create(
            AssetSpec("tenant-a", "model", AssetType.MODEL, "Model", "1.0.0", "agent-1")
        )
