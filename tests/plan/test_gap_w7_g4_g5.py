"""Gap closure — W7-G4/G5, CF-01, CF-04 tenant isolation at the store boundary.

The service-level memory test runs everywhere. The database tests require
ADF_TEST_DATABASE_URL and run as the non-owner adf_app role.
"""

from __future__ import annotations

import os
import uuid
from decimal import Decimal

import pytest

from adf.memory.service import MemoryAccessDenied, MemoryService
from adf.tenants.models import TenantContext

DATABASE_URL = os.environ.get("ADF_TEST_DATABASE_URL")
requires_db = pytest.mark.skipif(
    not DATABASE_URL, reason="ADF_TEST_DATABASE_URL not set"
)


def context(tenant: str) -> TenantContext:
    return TenantContext(
        principal_id="u1",
        org_id="o1",
        tenant_id=tenant,
        project_id="p1",
        roles=("operator",),
        assertion_id=f"as-{tenant}",
    )


def test_memory_service_partitions_by_tenant():
    service = MemoryService()
    service.write(context("tenant-a"), "decisions", "k", "a-value")
    assert service.read(context("tenant-a"), "decisions", "k") == "a-value"
    assert service.read(context("tenant-b"), "decisions", "k") is None
    assert service.keys(context("tenant-b"), "decisions") == ()


def test_negative_memory_service_requires_verified_context():
    with pytest.raises(MemoryAccessDenied):
        MemoryService().read(None, "decisions", "k")


@pytest.fixture()
def db():
    import psycopg

    from adf.tenants.rls import apply_rls

    connection = psycopg.connect(DATABASE_URL, autocommit=True)
    apply_rls(connection)
    yield connection
    connection.close()


@requires_db
def test_evidence_and_checkpoints_are_tenant_scoped(db):
    from adf.tenants.scoped_store import (
        list_evidence,
        load_checkpoint,
        put_evidence,
        save_checkpoint,
    )

    suffix = uuid.uuid4().hex[:8]
    put_evidence(db, context("tenant-a"), f"ev-{suffix}", "verification", "sha256:a")
    assert f"ev-{suffix}" in [
        item[0] for item in list_evidence(db, context("tenant-a"))
    ]
    assert list_evidence(db, context("tenant-b")) == []

    save_checkpoint(db, context("tenant-a"), f"ck-{suffix}", "wf1", {"step": 3})
    assert load_checkpoint(db, context("tenant-a"), f"ck-{suffix}") == {"step": 3}
    assert load_checkpoint(db, context("tenant-b"), f"ck-{suffix}") is None


@requires_db
def test_usage_is_idempotent_and_tenant_scoped(db):
    from adf.tenants.scoped_store import record_usage, unreconciled_usage, usage_total

    suffix = uuid.uuid4().hex[:8]
    event = f"use-{suffix}"
    assert record_usage(db, context("tenant-a"), event, Decimal("0.25")) is True
    assert record_usage(db, context("tenant-a"), event, Decimal("0.25")) is False
    assert usage_total(db, context("tenant-a")) >= Decimal("0.25")
    assert usage_total(db, context("tenant-b")) == Decimal("0")
    assert event in unreconciled_usage(db, context("tenant-a"))
    assert event not in unreconciled_usage(db, context("tenant-b"))
