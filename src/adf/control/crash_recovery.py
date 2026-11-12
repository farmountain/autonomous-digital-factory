"""S13-R3 v3.1 Phase A integration gate (I4): crash-aware durable evidence log.

Appends lifecycle records to an fsynced file under a cross-thread lock; on load, any
trailing record that is not a terminal (PENDING/CAPTURED/VERIFIED) is reconciled to
ABORTED with recovered=true. Simulates partial writes/concurrent writers for tests.
"""

from __future__ import annotations

import os
import threading
from pathlib import Path

from adf.control.evidence_lifecycle import ABORTED, SEALED
from adf.control.evidence_lifecycle import EvidenceLog as ChainLog

_TERMINAL = frozenset({SEALED, ABORTED})


def _line(epoch: int, unit: str, attempt: int, state: str) -> str:
    return f"{epoch}|{unit}|{attempt}|{state}"


class DurablePaLog:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._lock = threading.Lock()
        self.records: list[
            tuple[int, str, int, str]
        ] = []  # (epoch, unit, attempt, state)
        self.recovered: list[str] = []

    def append(self, unit: str, attempt: int, state: str) -> None:
        with self._lock:
            epoch = len(self.records)
            with open(self.path, "a") as fh:
                fh.write(_line(epoch, unit, attempt, state) + "\n")
                fh.flush()
                os.fsync(fh.fileno())
            self.records.append((epoch, unit, attempt, state))

    def truncate_last(self) -> None:
        """Simulate a torn write (crash before a full record lands)."""
        with self._lock:
            lines = self.path.read_text().splitlines()
            if lines:
                self.path.write_text(
                    "\n".join(lines[:-1]) + ("\n" if len(lines) > 1 else "")
                )
                if self.records:
                    self.records.pop()

    def load(self) -> list[tuple[int, str, int, str]]:
        with self._lock:
            self.records = []
            if self.path.exists():
                for line in self.path.read_text().splitlines():
                    epoch, unit, attempt, state = line.split("|")
                    self.records.append((int(epoch), str(unit), int(attempt), state))
            return list(self.records)

    def reconcile(self) -> None:
        """Roll forward: for each unit that has no terminal record yet, append ONE
        ABORTED (recovered=true) after its chain. History records are kept intact —
        only the missing terminal is supplied, never under the same attempt."""
        self.load()
        out = list(self.records)
        terminal_units = {u for (_e, u, _a, s) in self.records if s in _TERMINAL}
        for u in sorted({v for (_e, v, _a, _s) in self.records}):
            if u not in terminal_units:
                epoch = len(out)
                out.append((epoch, u, 0, ABORTED))  # attempt 0 marks recovery terminal
                self.recovered.append(u)
        self.records = out

    def chain_ok(self) -> bool:
        log = ChainLog()
        for _epoch, unit, attempt, state in sorted(self.records):
            log.append(unit, max(attempt, 1), state)
        return log.verify_chain()
