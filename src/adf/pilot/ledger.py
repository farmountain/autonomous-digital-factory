"""Append-only hash-chained pilot budget ledger."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path


class BudgetExceeded(RuntimeError):
    """Raised when a pilot would exceed a recorded budget limit."""


@dataclass(frozen=True)
class BudgetLimits:
    per_attempt: float
    cumulative: float
    attempts: int


class BudgetLedger:
    """Append-only, tamper-evident record of pilot spend."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def _entries(self) -> list[dict]:
        if not self.path.is_file():
            return []
        return [json.loads(line) for line in self.path.read_text().splitlines() if line]

    def _last_hash(self) -> str:
        entries = self._entries()
        return entries[-1]["hash"] if entries else ""

    def spent(self, pilot_id: str) -> float:
        return sum(
            float(entry["payload"]["cost_usd"])
            for entry in self._entries()
            if entry["payload"]["pilot_id"] == pilot_id
        )

    def attempts(self, pilot_id: str) -> int:
        return sum(
            1 for entry in self._entries() if entry["payload"]["pilot_id"] == pilot_id
        )

    def append(
        self, pilot_id: str, attempt: int, cost_usd: float, note: str = ""
    ) -> None:
        payload = {
            "pilot_id": pilot_id,
            "attempt": attempt,
            "cost_usd": cost_usd,
            "note": note,
        }
        prev = self._last_hash()
        body = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256((prev + body).encode()).hexdigest()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(
                json.dumps({"payload": payload, "prev": prev, "hash": digest}) + "\n"
            )

    def verify(self) -> bool:
        prev = ""
        for entry in self._entries():
            body = json.dumps(entry["payload"], sort_keys=True, separators=(",", ":"))
            expected = hashlib.sha256((prev + body).encode()).hexdigest()
            if entry.get("prev") != prev or entry.get("hash") != expected:
                return False
            prev = entry["hash"]
        return True

    def preflight(self, pilot_id: str, limits: BudgetLimits, next_cap: float) -> None:
        if next_cap > limits.per_attempt:
            raise BudgetExceeded("per-attempt cap exceeded")
        if self.attempts(pilot_id) >= limits.attempts:
            raise BudgetExceeded("attempt cap exceeded")
        if self.spent(pilot_id) + next_cap > limits.cumulative:
            raise BudgetExceeded("cumulative cap exceeded")
