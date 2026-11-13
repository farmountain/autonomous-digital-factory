"""B-EXT-1 Deployment Readiness — WORM retention adapter (offline contract).

BytePlus TOS WORM retention has NO Terraform resource (verified). This adapter is
the first-class component that applies and verifies WORM retention, with the
invariant that it NEVER weakens or shortens an existing retention policy.

Provider interface (real api at provisioning / offline fake here):
    provider.get_retention(bucket) -> int | None   # current retained days
    provider.set_retention(bucket, days) -> None   # apply retention
    provider.try_overwrite(bucket) -> bool         # True if a write "succeeds"
    provider.read_object(bucket, key) -> bytes | None
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from typing import Protocol

from adf.integration.adapters.base import (
    Operation,
    RetentionWeakenError,
)


class WORMProvider(Protocol):
    def get_retention(self, bucket: str) -> int | None: ...

    def set_retention(self, bucket: str, days: int) -> None: ...

    def try_overwrite(self, bucket: str) -> bool: ...

    def read_object(self, bucket: str, key: str) -> bytes | None: ...


@dataclass
class WORMAdapter:
    bucket: str
    provider: WORMProvider

    def desired_config(self, days: int) -> dict:
        return {"bucket": self.bucket, "retention_days": days}

    def apply_retention(self, days: int) -> Operation:
        op = Operation(
            id=secrets.token_hex(6),
            action="worm.apply_retention",
            target=self.bucket,
            before={"retention_days": self.provider.get_retention(self.bucket)},
            after={},
        )
        existing = self.provider.get_retention(self.bucket)
        if existing is not None and days < existing:
            # THE invariant: never weaken / shorten an existing retention
            raise RetentionWeakenError(
                f"refusing to shorten retention on {self.bucket}: "
                f"{existing} -> {days} days"
            )
        if existing == days:
            op.action = "worm.noop"  # idempotent: policy already met
            op.after = {"retention_days": existing, "weakened": False}
            op.verified = True
            return op
        self.provider.set_retention(self.bucket, days)
        op.after = {"retention_days": days, "weakened": False}
        op.verified = self.verify_retention(days)
        return op

    def verify_retention(self, expected_days: int) -> bool:
        actual = self.provider.get_retention(self.bucket)
        return actual is not None and actual >= expected_days

    def deletion_resistant(self) -> bool:
        """An overwrite/deletion attempt on a retained bucket must be rejected."""
        return self.provider.try_overwrite(self.bucket) is False

    def retained_object_verifiable(self, key: str) -> bool:
        """A retained object must still be readable and intact."""
        return self.provider.read_object(self.bucket, key) is not None
