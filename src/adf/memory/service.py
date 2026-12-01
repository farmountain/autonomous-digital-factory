"""Tenant-scoped memory service (W7-G4).

The service boundary derives the tenant from a verified TenantContext and names
every record by tenant. A caller cannot read or overwrite another tenant's
records even with a known key, because the key is partitioned before lookup.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from adf.tenants.models import TenantContext


class MemoryAccessDenied(PermissionError):
    pass


@dataclass
class MemoryService:
    _records: dict[tuple[str, str, str], object] = field(default_factory=dict)

    @staticmethod
    def _partition(context: TenantContext | None) -> str:
        if context is None or not context.tenant_id or not context.assertion_id:
            raise MemoryAccessDenied("a verified tenant context is required")
        return context.tenant_id

    def write(
        self, context: TenantContext | None, namespace: str, key: str, value: object
    ) -> None:
        tenant = self._partition(context)
        self._records[(tenant, namespace, key)] = value

    def read(
        self, context: TenantContext | None, namespace: str, key: str
    ) -> object | None:
        tenant = self._partition(context)
        return self._records.get((tenant, namespace, key))

    def keys(self, context: TenantContext | None, namespace: str) -> tuple[str, ...]:
        tenant = self._partition(context)
        return tuple(
            key
            for (owner, space, key) in self._records
            if owner == tenant and space == namespace
        )
