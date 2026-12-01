"""Asset type registry and adapter protocol (W8-D3).

One adapter per asset type. An adapter declares which universal operations it
supports; the registry refuses an operation the adapter did not declare, so a
plugin cannot silently acquire capabilities.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from adf.assets.models import AssetOperation, AssetRecord, AssetType


class AssetAdapter(Protocol):
    adapter_id: str
    asset_type: AssetType
    allowed_operations: frozenset[AssetOperation]

    def verify(self, record: AssetRecord) -> bool: ...


@dataclass(frozen=True)
class Adapter:
    adapter_id: str
    asset_type: AssetType
    allowed_operations: frozenset[AssetOperation]
    verifier: Callable[[AssetRecord], bool]

    def __post_init__(self) -> None:
        if not self.adapter_id:
            raise ValueError("adapter requires an id")
        if not self.allowed_operations:
            raise ValueError("adapter must declare at least one operation")

    def verify(self, record: AssetRecord) -> bool:
        return bool(self.verifier(record))


class AssetRegistry:
    def __init__(self) -> None:
        self._by_type: dict[AssetType, Adapter] = {}
        self._ids: set[str] = set()

    def register(self, adapter: Adapter) -> None:
        if adapter.adapter_id in self._ids:
            raise ValueError(f"adapter {adapter.adapter_id} is already registered")
        if adapter.asset_type in self._by_type:
            raise ValueError(f"asset type {adapter.asset_type} already has an adapter")
        self._ids.add(adapter.adapter_id)
        self._by_type[adapter.asset_type] = adapter

    def get(self, asset_type: AssetType) -> Adapter:
        try:
            return self._by_type[asset_type]
        except KeyError as error:
            raise ValueError(f"no adapter for {asset_type}") from error

    def authorize(self, asset_type: AssetType, operation: AssetOperation) -> Adapter:
        adapter = self.get(asset_type)
        if operation not in adapter.allowed_operations:
            raise PermissionError(
                f"{adapter.adapter_id} may not perform {operation.value}"
            )
        return adapter

    def types(self) -> tuple[AssetType, ...]:
        return tuple(sorted(self._by_type, key=lambda item: item.value))
