"""Universal asset operation engine (W8-D4).

Five operations with explicit guards. A denial is a recorded result, not an
exception: policy outcomes must be observable. Malformed requests still raise.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from adf.assets.models import (
    AssetOperation,
    AssetRecord,
    Lifecycle,
    Relation,
)
from adf.assets.registry import AssetRegistry


@dataclass(frozen=True)
class OperationRequest:
    operation: AssetOperation
    asset: AssetRecord
    actor: str
    payload: dict = field(default_factory=dict)
    evidence_ref: str = ""


@dataclass(frozen=True)
class OperationResult:
    operation: AssetOperation
    asset_key: str
    status: str
    reasons: tuple[str, ...] = ()
    evidence_ref: str = ""

    @property
    def applied(self) -> bool:
        return self.status == "APPLIED"

    def as_dict(self) -> dict:
        return {
            "operation": self.operation.value,
            "asset_key": self.asset_key,
            "status": self.status,
            "reasons": list(self.reasons),
            "evidence_ref": self.evidence_ref,
        }


class OperationEngine:
    def __init__(self, registry: AssetRegistry) -> None:
        self.registry = registry
        self.log: list[OperationResult] = []

    def apply(self, request: OperationRequest) -> OperationResult:
        if not request.actor:
            raise ValueError("operation requires an actor")
        try:
            self.registry.authorize(
                request.asset.identity.asset_type, request.operation
            )
        except PermissionError as error:
            return self._record(request, "DENIED", (str(error),))

        reasons = self._guard(request)
        if reasons:
            return self._record(request, "DENIED", reasons)

        self._mutate(request)
        return self._record(request, "APPLIED", (), request.evidence_ref)

    def _guard(self, request: OperationRequest) -> tuple[str, ...]:
        asset = request.asset
        operation = request.operation
        if operation is AssetOperation.CREATE:
            if asset.lifecycle is not Lifecycle.DRAFT:
                return ("CREATE requires a DRAFT asset",)
            if not request.payload.get("name"):
                return ("CREATE requires a name",)
        elif operation is AssetOperation.MODIFY:
            if asset.lifecycle not in {Lifecycle.ACTIVE, Lifecycle.DEPRECATED}:
                return ("MODIFY requires an ACTIVE or DEPRECATED asset",)
            if not request.payload:
                return ("MODIFY requires a change payload",)
        elif operation is AssetOperation.COMPOSE:
            composed = [
                relation
                for relation in asset.relationships
                if relation.relation is Relation.COMPOSES
            ]
            if len(composed) < 2:
                return ("COMPOSE requires at least two composed assets",)
        elif operation is AssetOperation.EXECUTE:
            if not asset.metadata.get("verified"):
                return ("EXECUTE requires a verified asset",)
            if not request.evidence_ref:
                return ("EXECUTE requires an evidence reference",)
        return ()

    def _mutate(self, request: OperationRequest) -> None:
        if request.operation is AssetOperation.CREATE:
            request.asset.metadata["created_by"] = request.actor
        elif request.operation is AssetOperation.MODIFY:
            request.asset.metadata["modified_by"] = request.actor
        elif request.operation is AssetOperation.COMPOSE:
            request.asset.metadata["composed"] = True
        elif request.operation is AssetOperation.CONFIGURE:
            request.asset.metadata.update(request.payload)
        elif request.operation is AssetOperation.EXECUTE:
            request.asset.metadata["last_execution_evidence"] = request.evidence_ref

    def _record(
        self,
        request: OperationRequest,
        status: str,
        reasons: tuple[str, ...],
        evidence_ref: str = "",
    ) -> OperationResult:
        result = OperationResult(
            operation=request.operation,
            asset_key=request.asset.identity.key,
            status=status,
            reasons=reasons,
            evidence_ref=evidence_ref,
        )
        self.log.append(result)
        return result
