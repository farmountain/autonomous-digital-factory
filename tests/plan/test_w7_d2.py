"""W7-D2 — live PostgreSQL RLS isolation (requires ADF_TEST_DATABASE_URL)."""

from __future__ import annotations

import os

import pytest

psycopg = pytest.importorskip("psycopg")

from adf.tenants import rls  # noqa: E402

DSN = os.environ.get("ADF_TEST_DATABASE_URL", "")
if not DSN:
    pytest.skip("ADF_TEST_DATABASE_URL not set", allow_module_level=True)


@pytest.fixture()
def connection():
    with psycopg.connect(DSN, autocommit=False) as conn:
        conn.execute("DROP TABLE IF EXISTS tenant_artifacts")
        rls.apply_rls(conn)
        conn.commit()
        rls.activate_app_role(conn)
        yield conn
        conn.rollback()


def test_rls_is_enabled_and_forced(connection):
    assert rls.rls_enabled(connection) == (True, True)


def test_same_tenant_rows_are_visible_and_cross_tenant_rows_are_not(connection):
    rls.insert_artifact(connection, "tenant-a", "a-1", {"kind": "api"})
    rls.insert_artifact(connection, "tenant-b", "b-1", {"kind": "api"})
    connection.commit()

    rls.set_tenant(connection, "tenant-a")
    assert rls.select_artifacts(connection) == [("a-1", "tenant-a")]

    rls.set_tenant(connection, "tenant-b")
    assert rls.select_artifacts(connection) == [("b-1", "tenant-b")]


def test_negative_cross_tenant_read_and_update_are_denied(connection):
    rls.insert_artifact(connection, "tenant-a", "a-1", {"kind": "api"})
    connection.commit()

    rls.set_tenant(connection, "tenant-b")
    assert rls.select_artifacts(connection) == []
    assert rls.update_artifact(connection, "a-1", {"kind": "tampered"}) == 0


def test_negative_write_without_tenant_context_is_rejected(connection):
    with connection.cursor() as cursor:
        cursor.execute("SELECT set_config('adf.tenant_id', '', false)")
        with pytest.raises(psycopg.errors.Error):
            cursor.execute(
                "INSERT INTO tenant_artifacts (artifact_id, tenant_id) "
                "VALUES ('no-context', 'tenant-a')"
            )
    connection.rollback()


def test_negative_cross_tenant_insert_is_rejected(connection):
    rls.set_tenant(connection, "tenant-b")
    with pytest.raises(psycopg.errors.Error):
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO tenant_artifacts (artifact_id, tenant_id) "
                "VALUES ('forged', 'tenant-a')"
            )
    connection.rollback()


def test_negative_invalid_tenant_id_is_rejected():
    with pytest.raises(ValueError, match="invalid tenant id"):
        rls.validate_tenant_id("tenant-a; DROP TABLE tenant_artifacts")
