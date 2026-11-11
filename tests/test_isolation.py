"""Tenant isolation at the data boundary (Week 5 Day 4)."""

import pytest

from adf.governance.tenant import TenantAccessError, TenantContext, TenantStore


def acme():
    return TenantContext("acme", "agent-acme")


def globex():
    return TenantContext("globex", "agent-globex")


def test_tenant_cannot_read_another_tenants_item(tmp_path):
    store = TenantStore(tmp_path / "tenants.db")
    store.put(acme(), "artifact-1", "secret payload")

    assert store.get(acme(), "artifact-1") == "secret payload"
    assert store.get(globex(), "artifact-1") is None


def test_tenant_cannot_overwrite_another_tenants_item(tmp_path):
    store = TenantStore(tmp_path / "tenants.db")
    store.put(acme(), "artifact-1", "acme data")
    store.put(globex(), "artifact-1", "globex data")

    assert store.get(acme(), "artifact-1") == "acme data"
    assert store.get(globex(), "artifact-1") == "globex data"


def test_a_reused_connection_does_not_leak_tenant_context(tmp_path):
    store = TenantStore(tmp_path / "shared.db")
    store.put(acme(), "k", "a")
    store.put(globex(), "k", "b")

    for _ in range(5):
        assert store.get(acme(), "k") == "a"
        assert store.get(globex(), "k") == "b"


def test_effects_are_partitioned_by_tenant(tmp_path):
    store = TenantStore(tmp_path / "effects.db")
    store.record_effect(acme(), "key-1", "VERIFIED")
    store.record_effect(globex(), "key-1", "RECONCILIATION_REQUIRED")

    assert store.effect_state(acme(), "key-1") == "VERIFIED"
    assert store.effect_state(globex(), "key-1") == "RECONCILIATION_REQUIRED"


def test_counts_are_scoped(tmp_path):
    store = TenantStore(tmp_path / "counts.db")
    store.put(acme(), "1", "x")
    store.put(acme(), "2", "y")
    store.put(globex(), "3", "z")

    assert store.count(acme()) == 2
    assert store.count(globex()) == 1


def test_cross_tenant_require_raises():
    with pytest.raises(TenantAccessError, match="may not access"):
        acme().require("globex")


def test_tenant_context_requires_identity():
    with pytest.raises(ValueError):
        TenantContext("", "subject")
    with pytest.raises(ValueError):
        TenantContext("acme", "")


def test_empty_store_returns_none_not_an_error(tmp_path):
    store = TenantStore(tmp_path / "empty.db")

    assert store.get(acme(), "missing") is None
    assert store.effect_state(acme(), "missing") is None


def test_store_can_be_closed(tmp_path):
    store = TenantStore(tmp_path / "close.db")
    store.put(acme(), "k", "v")

    store.close()
