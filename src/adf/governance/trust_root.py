"""S13-R3 v3.1 Phase A slice: two-key protected trust-root changes (V3.1-6).

Any trust-root or pin change requires two DISTINCT reviewer keys; a change carrying
fewer than two distinct keys is rejected by the system (not by documentation).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field


@dataclass
class TrustRoot:
    """Server-enforced two-key rule: two distinct key ids are required to mutate."""

    version: int = 1
    pinned: dict = field(default_factory=dict)
    _history: list[tuple] = field(default_factory=list)

    def request_change(self, new_pinned: dict, key_ids: list[str]) -> None:
        distinct = set(key_ids)
        if len(distinct) < 2:
            raise PermissionError("trust-root change requires two DISTINCT keys")
        self.version += 1
        self._history.append((self.version, dict(new_pinned), sorted(distinct)))
        self.pinned = dict(new_pinned)

    def single_credential_change_is_rejected(
        self, new_pinned: dict, key_id: str
    ) -> bool:
        try:
            self.request_change(new_pinned, [key_id])
            return False
        except PermissionError:
            return True

    def digest_of(self, payload: dict) -> str:
        return hashlib.sha256(
            f"{self.version}:{sorted(payload.items())}".encode()
        ).hexdigest()
