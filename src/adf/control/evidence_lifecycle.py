"""S13-R3 v3.1 Phase A: evidence lifecycle (V3-03) with fail-closed transitions.

One hash-chained log for every lifecycle record (PENDING, CAPTURED, VERIFIED, SEALED,
ABORTED, RECOVERY); strict legal-transition table; at most one non-ABORTED terminal
per unit; all units remain in the intention-to-treat denominator. Exposes the counts
the validity monitor and claims gate rely on.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

PENDING = "PENDING"
CAPTURED = "CAPTURED"
VERIFIED = "VERIFIED"
SEALED = "SEALED"
ABORTED = "ABORTED"
RECOVERY = "RECOVERY"

_TERMINAL = frozenset({SEALED, ABORTED})

# fail-closed legal transitions (any unspecified transition is disallowed)
_TRANSITIONS: dict[str, frozenset[str]] = {
    PENDING: frozenset({CAPTURED, ABORTED, RECOVERY}),
    CAPTURED: frozenset({VERIFIED, ABORTED, RECOVERY}),
    VERIFIED: frozenset({SEALED, ABORTED, RECOVERY}),
    RECOVERY: frozenset({VERIFIED, ABORTED}),
    SEALED: frozenset(),
    ABORTED: frozenset(),
}


@dataclass(frozen=True)
class EvidenceRecord:
    unit_id: str
    attempt_no: int
    state: str
    prev_anchor: str = "GENESIS"

    def link(self) -> str:
        return hashlib.sha256(
            (self.unit_id + ":" + str(self.attempt_no) + ":" + self.state).encode()
        ).hexdigest()

    def anchor(self, prev: str) -> str:
        return hashlib.sha256((prev + self.link()).encode()).hexdigest()


def allowed_transition(from_state: str, to_state: str) -> bool:
    return to_state in _TRANSITIONS.get(from_state, frozenset())


class EvidenceLog:
    """Append-only log with fail-closed transitions and single-terminal-per-unit."""

    def __init__(self) -> None:
        self._records: list[EvidenceRecord] = []
        self._unit_state: dict[str, str] = {}  # latest state per unit
        self._terminal_units: dict[str, str] = {}  # unit -> terminal state
        self.anchor = "GENESIS"

    def append(self, unit_id: str, attempt_no: int, state: str) -> EvidenceRecord:
        prev = self._unit_state.get(unit_id)
        if prev is not None and not allowed_transition(prev, state):
            raise ValueError(
                f"fail-closed: illegal transition {prev} -> {state} for unit {unit_id}"
            )
        if unit_id in self._terminal_units:
            raise ValueError(
                f"fail-closed: unit {unit_id} already has a terminal record"
            )
        # note: RECOVERY after PENDINGLOST is handled as an explicit ABORTED write
        rec = EvidenceRecord(unit_id, attempt_no, state, prev_anchor=self.anchor)
        self.anchor = rec.anchor(self.anchor)
        self._records.append(rec)
        self._unit_state[unit_id] = state
        if state in _TERMINAL:
            self._terminal_units[unit_id] = state
        return rec

    def state_of(self, unit_id: str) -> str | None:
        return self._unit_state.get(unit_id)

    def itt_denominator(self) -> set[str]:
        return set(self._unit_state)

    def counts(self) -> dict[str, int]:
        out = {s: 0 for s in _TERMINAL}
        out["PENDING"] = 0
        for rec in self._records:
            out[rec.state] = out.get(rec.state, 0) + 1
        return out

    def verify_chain(self) -> bool:
        prev = "GENESIS"
        for rec in self._records:
            if rec.prev_anchor != prev:
                return False
            prev = rec.anchor(prev)
        return prev == self.anchor
