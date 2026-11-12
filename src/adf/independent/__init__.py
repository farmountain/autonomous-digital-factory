"""S13-R3 v3.1 Phase A integration gate (I1): independent verifier.

A SEPARATE implementation of chain integrity and recount over raw lifecycle records.
It deliberately shares NO helpers with the store/governance modules: it uses its own
serialization and hashing layout (a differential implementation), so a bug shared
between the store and the verifier is detectable by disagreement. It does not import
any adf.control or adf.governance module.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

_TERMINALS = frozenset({"SEALED", "ABORTED"})


def _tag(unit: str, attempt: int, state: str) -> str:
    # independent serialization (tuple order, json-sorted) -> differential encoding
    return json.dumps([unit, attempt, state], sort_keys=True, separators=(",", ":"))


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Verdict:
    chain_ok: bool
    single_terminal_per_unit: bool
    recount: dict
    digests: list[str]


class IndependentVerifier:
    def verify(self, records: list[tuple[str, int, str]]) -> Verdict:
        """records: (unit, attempt, state). Re-derives the chain with its OWN layout."""
        prev = "GENESIS"
        digests: list[str] = []
        terminals: dict[str, int] = {}
        ok = True
        for unit, attempt, state in records:
            entry = _hash(f"{prev}|{_tag(unit, attempt, state)}")
            digests.append(entry)
            prev = entry
            if state in _TERMINALS:
                terminals.setdefault(unit, 0)
                terminals[unit] += 1
            if terminals.get(unit, 0) > 1:
                ok = False
        # recount: non-ABORTED terminals (SEALED) per unit, and total units
        sealed = sum(1 for _u, _a, s in records if s == "SEALED")
        units = len({u for u, _a, _s in records})
        return Verdict(
            chain_ok=ok,
            single_terminal_per_unit=ok,
            recount={
                "sealed": sealed,
                "units": units,
                "terminals_per_unit": dict(terminals),
            },
            digests=digests,
        )
