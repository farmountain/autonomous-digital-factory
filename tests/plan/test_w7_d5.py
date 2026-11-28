"""W7-D5 — locks, expiry and fencing tokens."""

from __future__ import annotations

import pytest

from adf.tenants.locking import LockConflict, LockTable


def test_lock_is_exclusive_per_resource():
    table = LockTable()
    first = table.acquire("proj-1", "tenant-a", "worker-1", now=0.0)
    with pytest.raises(LockConflict, match="held by"):
        table.acquire("proj-1", "tenant-b", "worker-2", now=1.0)
    other = table.acquire("proj-2", "tenant-b", "worker-2", now=1.0)
    assert first.resource_key != other.resource_key


def test_expiry_allows_a_new_owner_with_a_higher_fencing_token():
    table = LockTable()
    first = table.acquire("proj-1", "tenant-a", "worker-1", now=0.0, ttl_s=5)
    second = table.acquire("proj-1", "tenant-a", "worker-2", now=6.0, ttl_s=5)
    assert second.fencing_token > first.fencing_token
    with pytest.raises(LockConflict, match="stale fencing token"):
        table.assert_owner(first, now=6.5)


def test_heartbeat_extends_the_lease():
    table = LockTable()
    lock = table.acquire("proj-1", "tenant-a", "worker-1", now=0.0, ttl_s=5)
    renewed = table.heartbeat(lock, now=4.0, ttl_s=10)
    assert renewed.expires_at == 14.0
    table.assert_owner(renewed, now=13.0)


def test_release_allows_reacquisition():
    table = LockTable()
    lock = table.acquire("proj-1", "tenant-a", "worker-1", now=0.0)
    table.release(lock, now=1.0)
    assert table.holder("proj-1", now=1.0) is None
    again = table.acquire("proj-1", "tenant-a", "worker-2", now=2.0)
    assert again.fencing_token > lock.fencing_token


def test_negative_stale_or_foreign_release_is_rejected():
    table = LockTable()
    lock = table.acquire("proj-1", "tenant-a", "worker-1", now=0.0, ttl_s=5)
    table.acquire("proj-1", "tenant-a", "worker-2", now=6.0, ttl_s=5)
    with pytest.raises(LockConflict, match="stale fencing token"):
        table.release(lock, now=6.5)

    table2 = LockTable()
    held = table2.acquire("proj-1", "tenant-a", "worker-1", now=0.0)
    forged = type(held)(
        lock_id=held.lock_id,
        resource_key=held.resource_key,
        tenant_id="tenant-b",
        owner_id="worker-2",
        fencing_token=held.fencing_token,
        expires_at=held.expires_at,
    )
    with pytest.raises(LockConflict, match="another owner"):
        table2.release(forged, now=0.5)


def test_negative_expired_heartbeat_and_bad_ttl_are_rejected():
    table = LockTable()
    lock = table.acquire("proj-1", "tenant-a", "worker-1", now=0.0, ttl_s=1)
    with pytest.raises(LockConflict, match="expired"):
        table.heartbeat(lock, now=2.0)
    with pytest.raises(ValueError, match="ttl"):
        table.acquire("proj-2", "tenant-a", "worker-1", now=0.0, ttl_s=0)
