"""Universal asset contract and compatibility rules (W8-D2).

A contract is a Pydantic model that also emits JSON Schema. Compatibility is
checked structurally: removing a required field, adding a required field, or
changing the asset type is breaking; adding an optional field is not.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from adf.assets.models import AssetType

_SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


class AssetContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    asset_type: AssetType
    schema_uri: str = Field(min_length=1)
    version: str
    required_fields: tuple[str, ...] = Field(min_length=1)
    optional_fields: tuple[str, ...] = ()
    compliance: Literal["L1", "L2", "L3"] = "L1"

    @field_validator("version")
    @classmethod
    def _version(cls, value: str) -> str:
        if not _SEMVER.match(value):
            raise ValueError("contract version must be MAJOR.MINOR.PATCH")
        return value

    @model_validator(mode="after")
    def _disjoint(self) -> AssetContract:
        overlap = set(self.required_fields) & set(self.optional_fields)
        if overlap:
            raise ValueError(
                f"fields cannot be both required and optional: {sorted(overlap)}"
            )
        return self

    def json_schema(self) -> dict:
        schema = self.model_json_schema()
        schema["x-adf-asset-type"] = self.asset_type.value
        schema["x-adf-contract-version"] = self.version
        return schema


def validate_payload(contract: AssetContract, payload: dict) -> tuple[str, ...]:
    """Return violations; empty means the payload conforms to the contract."""
    violations: list[str] = []
    if not isinstance(payload, dict):
        return ("payload must be an object",)
    missing = [field for field in contract.required_fields if field not in payload]
    if missing:
        violations.append(f"missing required fields: {sorted(missing)}")
    allowed = set(contract.required_fields) | set(contract.optional_fields)
    extra = sorted(set(payload) - allowed)
    if extra:
        violations.append(f"undeclared fields: {extra}")
    return tuple(violations)


@dataclass(frozen=True)
class CompatibilityResult:
    compatible: bool
    breaking: tuple[str, ...]

    def as_dict(self) -> dict:
        return {"compatible": self.compatible, "breaking": list(self.breaking)}


def check_compatibility(old: AssetContract, new: AssetContract) -> CompatibilityResult:
    breaking: list[str] = []
    if old.asset_type is not new.asset_type:
        breaking.append("asset type changed")
    if old.version.split(".")[0] != new.version.split(".")[0]:
        breaking.append("major version changed")
    removed = set(old.required_fields) - set(new.required_fields)
    if removed:
        breaking.append(f"required fields removed: {sorted(removed)}")
    added_required = set(new.required_fields) - set(old.required_fields)
    if added_required:
        breaking.append(f"required fields added: {sorted(added_required)}")
    promoted = set(old.optional_fields) & set(new.required_fields)
    if promoted:
        breaking.append(f"optional fields became required: {sorted(promoted)}")
    return CompatibilityResult(compatible=not breaking, breaking=tuple(breaking))
