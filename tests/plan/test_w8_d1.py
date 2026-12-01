"""W8-D1 — asset ontology: types, identity, lifecycle, relationships."""

from __future__ import annotations

import pytest

from adf.assets import (
    AssetIdentity,
    AssetRecord,
    AssetRelationship,
    AssetType,
    Lifecycle,
    Relation,
)


def identity(asset_id: str = "asset-1", version: str = "1.0.0") -> AssetIdentity:
    return AssetIdentity(
        tenant_id="tenant-a",
        asset_id=asset_id,
        asset_type=AssetType.API,
        name="Expense API",
        version=version,
    )


def test_identity_is_tenant_scoped_and_versioned():
    first = identity()
    second = identity(version="1.0.1")
    assert first.key == "tenant-a/asset-1@1.0.0"
    assert first.key != second.key
    assert first.asset_type is AssetType.API


def test_lifecycle_transitions_follow_the_ontology():
    record = AssetRecord(identity())
    record.transition(Lifecycle.ACTIVE)
    record.transition(Lifecycle.DEPRECATED)
    record.transition(Lifecycle.ACTIVE)
    record.transition(Lifecycle.RETIRED)
    assert record.lifecycle is Lifecycle.RETIRED


def test_relationships_are_directional_and_deduplicated():
    source = AssetRecord(identity("source"))
    target = identity("target")
    relation = AssetRelationship(source.identity.key, Relation.DEPENDS_ON, target.key)
    source.relate(relation)
    source.relate(relation)
    assert source.dependencies() == (target.key,)


def test_negative_self_relationship_and_bad_version_are_rejected():
    with pytest.raises(ValueError, match="itself"):
        AssetRelationship("a/1@1.0.0", Relation.DEPENDS_ON, "a/1@1.0.0")
    with pytest.raises(ValueError, match="MAJOR.MINOR.PATCH"):
        identity(version="1.0")


def test_negative_illegal_transition_is_rejected():
    record = AssetRecord(identity())
    with pytest.raises(ValueError, match="illegal"):
        record.transition(Lifecycle.DEPRECATED)


def test_negative_relationship_must_originate_from_the_asset():
    record = AssetRecord(identity("source"))
    foreign = AssetRelationship("other/1@1.0.0", Relation.DEPENDS_ON, "x/1@1.0.0")
    with pytest.raises(ValueError, match="source"):
        record.relate(foreign)
