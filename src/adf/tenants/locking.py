"""Tenant-scoped resource locks with fencing tokens (W7-D5).

A lock is a lease. Expiry does not delete history: every acquisition gets a
monotonically increasing fencing token per resource, and an operation holding a
stale token is rejected even if it still believes it owns the lock.
"""

from __future__ import annotations

from dataclasses import dataclass, replace


class LockConflict(RuntimeError):
    pass


@dataclass(frozen=True)
class Lock:
    lock_id: str
    resource_key: str
    tenant_id: str
    owner_id: str
    fencing_token: int
    expires_at: float


class LockTable:
    def __init__(self) -> None:
        self._locks: dict[str, Lock] = {}
        self._tokens: dict[str, int] = {}

    def _next_token(self, key: str) -> int:
        token = self._tokens.get(key, 0) + 1
        self._tokens[key] = token
        return token

    def acquire(
        self,
        resource_key: str,
        tenant_id: str,
        owner_id: str,
        *,
        now: float,
        ttl_s: float = 30.0,
    ) -> Lock:
        if ttl_s <= 0:
            raise ValueError("ttl must be positive")
        if not resource_key or not tenant_id or not owner_id:
            raise ValueError("key, tenant and owner are required")
        current = self._locks.get(resource_key)
        if current is not None and current.expires_at > now:
            raise LockConflict(f"{resource_key} is held by {current.owner_id}")
        lock = Lock(
            lock_id=f"{resource_key}:{self._tokens.get(resource_key, 0) + 1}",
            resource_key=resource_key,
            tenant_id=tenant_id,
            owner_id=owner_id,
            fencing_token=self._next_token(resource_key),
            expires_at=now + ttl_s,
        )
        self._locks[resource_key] = lock
        return lock

    def heartbeat(self, lock: Lock, *, now: float, ttl_s: float = 30.0) -> Lock:
        current = self._current(lock, now)
        if ttl_s <= 0:
            raise ValueError("ttl must be positive")
        renewed = replace(current, expires_at=now + ttl_s)
        self._locks[lock.resource_key] = renewed
        return renewed

    def release(self, lock: Lock, *, now: float) -> None:
        self._current(lock, now)
        del self._locks[lock.resource_key]

    def assert_owner(self, lock: Lock, *, now: float) -> None:
        self._current(lock, now)

    def _current(self, lock: Lock, now: float) -> Lock:
        current = self._locks.get(lock.resource_key)
        if current is None:
            raise LockConflict("lock is not held")
        if current.fencing_token != lock.fencing_token:
            raise LockConflict("stale fencing token")
        if current.owner_id != lock.owner_id or current.tenant_id != lock.tenant_id:
            raise LockConflict("lock is held by another owner")
        if current.expires_at <= now:
            raise LockConflict("lock has expired")
        return current

    def holder(self, resource_key: str, *, now: float) -> Lock | None:
        current = self._locks.get(resource_key)
        if current is None or current.expires_at <= now:
            return None
        return current
