"""Database-backed tenant-scoped evidence, checkpoints and usage (W7-G5, CF-01, CF-04).

Every operation activates the non-owner app role and sets the tenant from a
verified TenantContext; the database then enforces the same tenant on read and
write. The application never passes a tenant id taken from a payload.
"""

from __future__ import annotations

import json
from decimal import Decimal
from typing import Any

from adf.tenants.models import TenantContext
from adf.tenants.rls import activate_app_role, set_tenant


def _activate(connection: Any, context: TenantContext) -> None:
    activate_app_role(connection)
    set_tenant(connection, context.tenant_id)


def put_evidence(
    connection: Any, context: TenantContext, evidence_id: str, kind: str, digest: str
) -> None:
    _activate(connection, context)
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO tenant_evidence (evidence_id, tenant_id, kind, digest) "
            "VALUES (%s, %s, %s, %s)",
            (evidence_id, context.tenant_id, kind, digest),
        )


def list_evidence(connection: Any, context: TenantContext) -> list[tuple[str, str]]:
    _activate(connection, context)
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT evidence_id, kind FROM tenant_evidence ORDER BY evidence_id"
        )
        return [(row[0], row[1]) for row in cursor.fetchall()]


def save_checkpoint(
    connection: Any,
    context: TenantContext,
    checkpoint_id: str,
    workflow_id: str,
    state: dict,
) -> None:
    _activate(connection, context)
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO tenant_checkpoints "
            "(checkpoint_id, tenant_id, workflow_id, state) "
            "VALUES (%s, %s, %s, %s::jsonb) "
            "ON CONFLICT (checkpoint_id) DO UPDATE SET state = EXCLUDED.state",
            (checkpoint_id, context.tenant_id, workflow_id, json.dumps(state)),
        )


def load_checkpoint(
    connection: Any, context: TenantContext, checkpoint_id: str
) -> dict | None:
    _activate(connection, context)
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT state FROM tenant_checkpoints WHERE checkpoint_id = %s",
            (checkpoint_id,),
        )
        row = cursor.fetchone()
        return dict(row[0]) if row else None


def record_usage(
    connection: Any, context: TenantContext, event_id: str, amount_usd: Decimal | float
) -> bool:
    amount = Decimal(str(amount_usd))
    if amount < 0:
        raise ValueError("usage amount cannot be negative")
    _activate(connection, context)
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO tenant_usage (event_id, tenant_id, amount_usd) "
            "VALUES (%s, %s, %s) "
            "ON CONFLICT (event_id) DO NOTHING",
            (event_id, context.tenant_id, amount),
        )
        return cursor.rowcount == 1


def usage_total(connection: Any, context: TenantContext) -> Decimal:
    _activate(connection, context)
    with connection.cursor() as cursor:
        cursor.execute("SELECT COALESCE(SUM(amount_usd), 0) FROM tenant_usage")
        return Decimal(str(cursor.fetchone()[0]))


def unreconciled_usage(connection: Any, context: TenantContext) -> list[str]:
    _activate(connection, context)
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT event_id FROM tenant_usage WHERE NOT reconciled ORDER BY event_id"
        )
        return [row[0] for row in cursor.fetchall()]
