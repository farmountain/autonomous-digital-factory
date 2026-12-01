"""Multi-asset factory orchestration for the W8 capstone (W8-D7).

Creates typed assets through the operation engine, wires dependencies in the
graph, verifies each asset independently, and emits a release manifest that
binds asset and verification digests. Release fails closed if any asset is
unverified.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from adf.assets.graph import AssetGraph, Dependency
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
from adf.assets.registry import AssetRegistry
from adf.assets.verification import (
    ReleaseManifest,
    VerificationMatrix,
    VerificationResult,
    build_manifest,
)


@dataclass(frozen=True)
class AssetSpec:
    tenant_id: str
    asset_id: str
    asset_type: AssetType
    name: str
    version: str
    generator: str
    payload: dict = field(default_factory=dict)


class MultiAssetFactory:
    def __init__(
        self,
        registry: AssetRegistry,
        matrix: VerificationMatrix,
        engine: OperationEngine | None = None,
    ) -> None:
        self.registry = registry
        self.matrix = matrix
        self.engine = engine or OperationEngine(registry)
        self.graph = AssetGraph()
        self.records: dict[str, AssetRecord] = {}

    def create(self, spec: AssetSpec) -> AssetRecord:
        record = AssetRecord(
            AssetIdentity(
                spec.tenant_id, spec.asset_id, spec.asset_type, spec.name, spec.version
            )
        )
        result = self.engine.apply(
            OperationRequest(
                operation=AssetOperation.CREATE,
                asset=record,
                actor=spec.generator,
                payload={"name": spec.name, **spec.payload},
            )
        )
        if not result.applied:
            raise ValueError(f"create denied: {result.reasons}")
        record.metadata["created_by"] = spec.generator
        record.transition(Lifecycle.ACTIVE)
        self.records[record.identity.key] = record
        self.graph.add_asset(record)
        return record

    def depend(
        self, source: AssetRecord, target: AssetRecord, requirement: str = ">=1.0.0"
    ) -> None:
        self.graph.add_dependency(
            Dependency(source.identity.key, target.identity.key, requirement)
        )
        source.relate(
            AssetRelationship(
                source.identity.key, Relation.DEPENDS_ON, target.identity.key
            )
        )

    def compose(self, composite: AssetRecord, parts: tuple[AssetRecord, ...]) -> None:
        if len(parts) < 2:
            raise ValueError("compose needs at least two parts")
        for part in parts:
            composite.relate(
                AssetRelationship(
                    composite.identity.key, Relation.COMPOSES, part.identity.key
                )
            )
        result = self.engine.apply(
            OperationRequest(
                operation=AssetOperation.COMPOSE,
                asset=composite,
                actor="factory",
            )
        )
        if not result.applied:
            raise ValueError(f"compose denied: {result.reasons}")

    def verify(self, record: AssetRecord, verifier_id: str) -> VerificationResult:
        return self.matrix.verify(record, verifier_id=verifier_id)

    def release(
        self, records: list[AssetRecord], verifier_ids: dict[str, str]
    ) -> ReleaseManifest:
        results = [
            self.verify(record, verifier_ids[record.identity.key]) for record in records
        ]
        return build_manifest(records, results)
