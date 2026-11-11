"""Trusted tenant context and tenant-scoped storage.

The tenant is derived from the authenticated principal and carried explicitly on
every call. There is no ambient session tenant: a reused connection cannot leak
the previous tenant's context because the tenant is a bound parameter, and every
query filters on it.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path


class TenantAccessError(PermissionError):
    pass


@dataclass(frozen=True)
class TenantContext:
    tenant_id: str
    subject: str

    def __post_init__(self) -> None:
        if not self.tenant_id or not self.subject:
            raise ValueError("tenant context requires tenant_id and subject.")

    def require(self, resource_tenant: str) -> None:
        if resource_tenant != self.tenant_id:
            raise TenantAccessError(
                f"tenant {self.tenant_id} may not access {resource_tenant}"
            )


SCHEMA = """
CREATE TABLE IF NOT EXISTS tenant_items (
    tenant_id TEXT NOT NULL,
    item_id TEXT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (tenant_id, item_id)
);
CREATE TABLE IF NOT EXISTS tenant_effects (
    tenant_id TEXT NOT NULL,
    effect_key TEXT NOT NULL,
    state TEXT NOT NULL,
    PRIMARY KEY (tenant_id, effect_key)
);
"""


class TenantStore:
    """Every method takes a TenantContext; no method reads an ambient tenant."""

    def __init__(self, path: str | Path = ":memory:") -> None:
        self.path = str(path)
        self._connection = sqlite3.connect(self.path, check_same_thread=False)
        self._connection.executescript(SCHEMA)
        self._connection.commit()

    def put(self, context: TenantContext, item_id: str, payload: str) -> None:
        self._connection.execute(
            "INSERT INTO tenant_items VALUES (?, ?, ?) "
            "ON CONFLICT(tenant_id, item_id) DO UPDATE SET payload = excluded.payload",
            (context.tenant_id, item_id, payload),
        )
        self._connection.commit()

    def get(self, context: TenantContext, item_id: str) -> str | None:
        row = self._connection.execute(
            "SELECT payload FROM tenant_items WHERE tenant_id = ? AND item_id = ?",
            (context.tenant_id, item_id),
        ).fetchone()
        return row[0] if row else None

    def record_effect(
        self, context: TenantContext, effect_key: str, state: str
    ) -> None:
        self._connection.execute(
            "INSERT INTO tenant_effects VALUES (?, ?, ?) "
            "ON CONFLICT(tenant_id, effect_key) DO UPDATE SET state = excluded.state",
            (context.tenant_id, effect_key, state),
        )
        self._connection.commit()

    def effect_state(self, context: TenantContext, effect_key: str) -> str | None:
        row = self._connection.execute(
            "SELECT state FROM tenant_effects WHERE tenant_id = ? AND effect_key = ?",
            (context.tenant_id, effect_key),
        ).fetchone()
        return row[0] if row else None

    def count(self, context: TenantContext) -> int:
        row = self._connection.execute(
            "SELECT COUNT(*) FROM tenant_items WHERE tenant_id = ?",
            (context.tenant_id,),
        ).fetchone()
        return int(row[0])

    def close(self) -> None:
        self._connection.close()
