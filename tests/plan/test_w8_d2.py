"""W8-D2 — universal asset contract, JSON Schema, compatibility."""

from __future__ import annotations

import pytest

from adf.assets.contract import (
    AssetContract,
    check_compatibility,
    validate_payload,
)
from adf.assets.models import AssetType


def contract(**overrides) -> AssetContract:
    base = dict(
        asset_type=AssetType.API,
        schema_uri="https://schemas.adf/expense-api",
        version="1.2.0",
        required_fields=("invoice_id", "amount"),
        optional_fields=("currency",),
    )
    base.update(overrides)
    return AssetContract(**base)


def test_contract_emits_json_schema_with_type_and_version():
    schema = contract().json_schema()
    assert schema["x-adf-asset-type"] == "API"
    assert schema["x-adf-contract-version"] == "1.2.0"
    assert "required_fields" in schema["properties"]


def test_payload_validation_accepts_declared_fields_only():
    assert validate_payload(contract(), {"invoice_id": "i", "amount": 1}) == ()
    assert (
        validate_payload(
            contract(), {"invoice_id": "i", "amount": 1, "currency": "SGD"}
        )
        == ()
    )


def test_compatible_change_adds_an_optional_field():
    result = check_compatibility(
        contract(), contract(optional_fields=("currency", "note"))
    )
    assert result.compatible is True
    assert result.breaking == ()


def test_negative_missing_and_undeclared_fields_are_reported():
    violations = validate_payload(contract(), {"amount": 1, "extra": True})
    assert any("missing required" in item for item in violations)
    assert any("undeclared" in item for item in violations)


def test_negative_required_field_removal_and_addition_are_breaking():
    removed = check_compatibility(contract(), contract(required_fields=("invoice_id",)))
    assert removed.compatible is False
    added = check_compatibility(
        contract(), contract(required_fields=("invoice_id", "amount", "vendor"))
    )
    assert added.compatible is False
    assert any("required fields added" in item for item in added.breaking)


def test_negative_major_version_and_type_change_are_breaking():
    assert (
        check_compatibility(
            contract(version="1.2.0"), contract(version="2.0.0")
        ).compatible
        is False
    )
    assert (
        check_compatibility(contract(), contract(asset_type=AssetType.AGENT)).compatible
        is False
    )


def test_negative_contract_rejects_bad_version_and_overlap():
    with pytest.raises(ValueError, match="MAJOR.MINOR.PATCH"):
        contract(version="1.2")
    with pytest.raises(ValueError, match="both required and optional"):
        contract(optional_fields=("invoice_id",))
