"""S13-R3 v3.1 Phase A: per-attempt witnessed PENDING gate (V3.1-2).

Every planner invocation, including every retry attempt, must be preceded by a fresh,
witnessed PENDING publication carrying a new nonce; the runner reads back its own
witnessed PENDING before calling the planner, and a post-call publish is forbidden.
The witness here is the interface; a server-side append-only witness is a deploy-time
dependency. Enforcement logic is fully testable offline.
"""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass, field


@dataclass
class WitnessLog:
    """In-process append-only witness used in tests; the real deployment binds this
    to an external append-only store the runner can only publish to (V3.1-1)."""

    _entries: list[dict] = field(default_factory=list)
    _consumed: set[str] = field(default_factory=set)

    def publish_pending(self, unit_id: str, attempt_no: int, nonce: str) -> str:
        rec_id = hashlib.sha256(
            (unit_id + ":" + str(attempt_no) + ":" + nonce).encode()
        ).hexdigest()
        self._entries.append({"rec_id": rec_id, "unit": unit_id, "attempt": attempt_no})
        return rec_id

    def witnessed(self, rec_id: str) -> bool:
        return any(e["rec_id"] == rec_id for e in self._entries)


class GuardedInvocation:
    def __init__(self, planner, witness: WitnessLog) -> None:
        self._planner = planner
        self._witness = witness
        self._attempts: dict[str, int] = {}

    def invoke(self, unit_id: str) -> object:
        """Require a fresh witnessed PENDING before the call; fail closed otherwise."""
        attempt_no = self._attempts.get(unit_id, 0) + 1
        nonce = secrets.token_hex(8)
        rec_id = self._witness.publish_pending(unit_id, attempt_no, nonce)
        if not self._witness.witnessed(rec_id):
            raise RuntimeError(
                f"fail-closed: PENDING not witnessed for {unit_id} attempt {attempt_no}"
            )
        self._attempts[unit_id] = attempt_no
        return self._planner(unit_id, attempt_no, nonce)

    def last_attempt(self, unit_id: str) -> int:
        return self._attempts.get(unit_id, 0)
