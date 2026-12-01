"""PostgreSQL row-level security for tenant-scoped artifacts (W7-D2).

The database, not the application, enforces tenant isolation: RLS is enabled
and FORCEd, and every read/write is filtered by the session's tenant setting.
The tenant value is never taken from an agent payload; callers set it from a
verified TenantContext.
"""

from __future__ import annotations

import re
from typing import Any

TENANT_SETTING = "adf.tenant_id"
_TENANT_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")

RLS_DDL: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS tenant_artifacts (
        artifact_id TEXT PRIMARY KEY,
        tenant_id   TEXT NOT NULL,
        payload     JSONB NOT NULL DEFAULT '{}'::jsonb
    )
    """,
    """
    DO $$
    BEGIN
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'adf_app') THEN
            CREATE ROLE adf_app NOLOGIN NOSUPERUSER NOBYPASSRLS;
        END IF;
    END
    $$
    """,
    "GRANT USAGE ON SCHEMA public TO adf_app",
    "GRANT SELECT, INSERT, UPDATE ON tenant_artifacts TO adf_app",
    "ALTER TABLE tenant_artifacts ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE tenant_artifacts FORCE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS tenant_isolation ON tenant_artifacts",
    """
    CREATE POLICY tenant_isolation ON tenant_artifacts
        USING (tenant_id = current_setting('adf.tenant_id', true))
        WITH CHECK (tenant_id = current_setting('adf.tenant_id', true))
    """,
    """
    CREATE TABLE IF NOT EXISTS tenant_evidence (
        evidence_id TEXT PRIMARY KEY,
        tenant_id   TEXT NOT NULL,
        kind        TEXT NOT NULL,
        digest      TEXT NOT NULL
    )
    """,
    "GRANT SELECT, INSERT ON tenant_evidence TO adf_app",
    "ALTER TABLE tenant_evidence ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE tenant_evidence FORCE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS tenant_evidence_isolation ON tenant_evidence",
    """
    CREATE POLICY tenant_evidence_isolation ON tenant_evidence
        USING (tenant_id = current_setting('adf.tenant_id', true))
        WITH CHECK (tenant_id = current_setting('adf.tenant_id', true))
    """,
    """
    CREATE TABLE IF NOT EXISTS tenant_checkpoints (
        checkpoint_id TEXT PRIMARY KEY,
        tenant_id     TEXT NOT NULL,
        workflow_id   TEXT NOT NULL,
        state         JSONB NOT NULL DEFAULT '{}'::jsonb
    )
    """,
    "GRANT SELECT, INSERT, UPDATE ON tenant_checkpoints TO adf_app",
    "ALTER TABLE tenant_checkpoints ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE tenant_checkpoints FORCE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS tenant_checkpoint_isolation ON tenant_checkpoints",
    """
    CREATE POLICY tenant_checkpoint_isolation ON tenant_checkpoints
        USING (tenant_id = current_setting('adf.tenant_id', true))
        WITH CHECK (tenant_id = current_setting('adf.tenant_id', true))
    """,
    """
    CREATE TABLE IF NOT EXISTS tenant_usage (
        event_id  TEXT PRIMARY KEY,
        tenant_id TEXT NOT NULL,
        amount_usd NUMERIC(14, 6) NOT NULL CHECK (amount_usd >= 0),
        reconciled BOOLEAN NOT NULL DEFAULT FALSE
    )
    """,
    "GRANT SELECT, INSERT, UPDATE ON tenant_usage TO adf_app",
    "ALTER TABLE tenant_usage ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE tenant_usage FORCE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS tenant_usage_isolation ON tenant_usage",
    """
    CREATE POLICY tenant_usage_isolation ON tenant_usage
        USING (tenant_id = current_setting('adf.tenant_id', true))
        WITH CHECK (tenant_id = current_setting('adf.tenant_id', true))
    """,
)

APP_ROLE = "adf_app"


def validate_tenant_id(tenant_id: str) -> str:
    if not _TENANT_PATTERN.match(tenant_id):
        raise ValueError("invalid tenant id")
    return tenant_id


def apply_rls(connection: Any) -> None:
    with connection.cursor() as cursor:
        for statement in RLS_DDL:
            cursor.execute(statement)


def activate_app_role(connection: Any) -> None:
    """Become the non-owner application role so RLS actually applies.

    A superuser (the docker bootstrap user) bypasses RLS even with FORCE, so
    isolation tests and app sessions must run as this role.
    """
    with connection.cursor() as cursor:
        cursor.execute(f"SET ROLE {APP_ROLE}")


def set_tenant(connection: Any, tenant_id: str) -> None:
    validate_tenant_id(tenant_id)
    with connection.cursor() as cursor:
        cursor.execute("SELECT set_config(%s, %s, false)", (TENANT_SETTING, tenant_id))


def insert_artifact(
    connection: Any, tenant_id: str, artifact_id: str, payload: dict | None = None
) -> None:
    set_tenant(connection, tenant_id)
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO tenant_artifacts (artifact_id, tenant_id, payload) "
            "VALUES (%s, %s, %s::jsonb)",
            (artifact_id, tenant_id, _json(payload or {})),
        )


def select_artifacts(connection: Any) -> list[tuple[str, str]]:
    with connection.cursor() as cursor:
        cursor.execute("SELECT artifact_id, tenant_id FROM tenant_artifacts")
        return [(row[0], row[1]) for row in cursor.fetchall()]


def update_artifact(connection: Any, artifact_id: str, payload: dict) -> int:
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE tenant_artifacts SET payload = %s::jsonb WHERE artifact_id = %s",
            (_json(payload), artifact_id),
        )
        return cursor.rowcount


def rls_enabled(connection: Any) -> tuple[bool, bool]:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT relrowsecurity, relforcerowsecurity FROM pg_class "
            "WHERE relname = 'tenant_artifacts'"
        )
        row = cursor.fetchone()
        return (bool(row[0]), bool(row[1])) if row else (False, False)


def _json(payload: dict) -> str:
    import json

    return json.dumps(payload, sort_keys=True)
