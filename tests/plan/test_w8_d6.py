"""W8-D6 — independent verification, provenance and release manifest."""

from __future__ import annotations

import pytest

from adf.assets.models import AssetIdentity, AssetRecord, AssetType
from adf.assets.verification import (
    VerificationMatrix,
    asset_digest,
    build_manifest,
)


def record(asset_id: str = "a1", generator: str = "agent-1") -> AssetRecord:
    item = AssetRecord(
        AssetIdentity("tenant-a", asset_id, AssetType.API, "API", "1.0.0")
    )
    item.metadata["created_by"] = generator
    return item


def matrix() -> VerificationMatrix:
    result = VerificationMatrix()
    result.register(AssetType.API, "independent-check", lambda rec: (True, ()))
    result.register(
        AssetType.API, "strict-check", lambda rec: (False, ("schema drift",))
    )
    return result


def test_independent_verifier_passes_and_binds_digests():
    item = record()
    result = matrix().verify(item, verifier_id="independent-check")
    assert result.passed is True
    assert result.evidence_digest == asset_digest(item)
    assert len(result.evidence_digest) == 64


def test_manifest_contains_only_verified_assets():
    item = record()
    result = matrix().verify(item, verifier_id="independent-check")
    manifest = build_manifest([item], [result])
    assert manifest.entries[0].asset_key == item.identity.key
    assert manifest.as_dict()["digest"] == manifest.digest


def test_digest_changes_when_the_asset_changes():
    item = record()
    before = asset_digest(item)
    item.metadata["tampered"] = True
    assert asset_digest(item) != before


def test_negative_generator_cannot_verify_its_own_asset():
    item = record(generator="agent-1")
    checks = matrix()
    checks.register(AssetType.API, "agent-1", lambda rec: (True, ()))
    result = checks.verify(item, verifier_id="agent-1")
    assert result.passed is False
    assert "sole verifier" in result.findings[0]


def test_negative_failed_verification_blocks_the_manifest():
    item = record()
    result = matrix().verify(item, verifier_id="strict-check")
    assert result.passed is False
    with pytest.raises(ValueError, match="not verified"):
        build_manifest([item], [result])


def test_negative_unknown_type_or_verifier_is_rejected():
    with pytest.raises(ValueError, match="no verifier"):
        matrix().verify(
            AssetRecord(AssetIdentity("t", "m", AssetType.MODEL, "M", "1.0.0")),
            verifier_id="independent-check",
        )
    with pytest.raises(ValueError, match="unknown verifier"):
        matrix().verify(record(), verifier_id="nobody")
