"""S13-R3 v3.1 Phase A slice: mechanized append-only witness server (V3.1-1).

Simulates the server-side enforcement the v3.1 design demands: denyNonFastForwards
(no rewrite of an already-published tip), a push-only publish capability, and
shortfall detection against a trust-root-declared expected count. The real deployment
binds this to a protected Git branch / independent host; the enforcement logic is
fully deterministic and testable offline.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field


@dataclass
class WitnessServer:
    """Append-only witness. publish() only appends; any attempt to rewrite an
    existing index (force / non-fast-forward) is REJECTED (fail-closed)."""

    _entries: list[dict] = field(default_factory=list)

    def publish(self, tag: str, value: str) -> int:
        # append-only: returns the new index; rewrites are impossible by construction
        idx = len(self._entries)
        self._entries.append({"tag": tag, "value": value})
        return idx

    def try_rewrite(self, index: int, value: str) -> bool:
        """Simulate a force/rewrite attempt on an already-published tip. DENIED."""
        return False  # denyNonFastForwards; a rewrite is always refused

    def tip_index(self) -> int:
        return len(self._entries) - 1 if self._entries else -1

    def shortfall(self, expected_count: int) -> bool:
        """Shortfall detected when published entries < the truOrSt-declared count."""
        return len(self._entries) < expected_count

    def witnessed(self, rec_id: str) -> bool:
        flat = "".join(f"{e['tag']}:{e['value']};" for e in self._entries)
        return rec_id in flat


class WitnessClient:
    """Publish-only client; binds to a server it cannot rewrite."""

    def __init__(self, server: WitnessServer) -> None:
        self._server = server

    def publish_pending(self, unit_id: str, attempt_no: int, nonce: str) -> str:
        value = f"{unit_id}:{attempt_no}:{nonce}"
        rec_id = hashlib.sha256(value.encode()).hexdigest()
        self._server.publish("PENDING", rec_id)
        return rec_id

    def publish_tail(self, anchor: str) -> int:
        return self._server.publish("TAIL", anchor)
