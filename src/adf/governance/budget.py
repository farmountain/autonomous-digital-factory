"""Durable, atomic budgets for workflow, task, agent and tool scopes.

Reservation is a single `BEGIN IMMEDIATE` transaction, so concurrent workers
cannot both spend the last unit. Counters live in SQLite, not in agent memory: a
restart cannot reset a budget.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS budgets (
    scope TEXT PRIMARY KEY,
    limit_amount REAL NOT NULL,
    spent REAL NOT NULL DEFAULT 0.0
);
"""


class BudgetExceeded(RuntimeError):
    pass


@dataclass(frozen=True)
class BudgetScope:
    kind: str
    key: str

    def __post_init__(self) -> None:
        if self.kind not in {"workflow", "task", "agent", "tool"}:
            raise ValueError(f"unknown budget scope: {self.kind}")
        if not self.key:
            raise ValueError("budget scope requires a key.")

    @property
    def id(self) -> str:
        return f"{self.kind}:{self.key}"


class BudgetLedger:
    def __init__(self, path: str | Path = ":memory:") -> None:
        self.path = str(path)
        self._connection = sqlite3.connect(
            self.path, timeout=10.0, isolation_level=None, check_same_thread=False
        )
        self._connection.executescript(SCHEMA)

    def set_limit(self, scope: BudgetScope, limit: float) -> None:
        if limit < 0:
            raise ValueError("limit must be non-negative.")
        self._connection.execute(
            "INSERT INTO budgets (scope, limit_amount, spent) VALUES (?, ?, 0.0) "
            "ON CONFLICT(scope) DO UPDATE SET limit_amount = excluded.limit_amount",
            (scope.id, float(limit)),
        )

    def remaining(self, scope: BudgetScope) -> float:
        row = self._connection.execute(
            "SELECT limit_amount - spent FROM budgets WHERE scope = ?", (scope.id,)
        ).fetchone()
        if row is None:
            raise KeyError(f"no budget for {scope.id}")
        return float(row[0])

    def spent(self, scope: BudgetScope) -> float:
        row = self._connection.execute(
            "SELECT spent FROM budgets WHERE scope = ?", (scope.id,)
        ).fetchone()
        if row is None:
            raise KeyError(f"no budget for {scope.id}")
        return float(row[0])

    def _cursor(self):
        return self._connection.cursor()

    def reserve(self, scope: BudgetScope, amount: float) -> bool:
        """Atomically reserve `amount`; False when it would exceed the limit."""

        if amount < 0:
            raise ValueError("amount must be non-negative.")

        cursor = self._cursor()
        try:
            cursor.execute("BEGIN IMMEDIATE")
            row = cursor.execute(
                "SELECT limit_amount, spent FROM budgets WHERE scope = ?", (scope.id,)
            ).fetchone()
            if row is None:
                raise KeyError(f"no budget for {scope.id}")
            limit_amount, spent = float(row[0]), float(row[1])
            if spent + amount > limit_amount + 1e-9:
                cursor.execute("ROLLBACK")
                return False
            cursor.execute(
                "UPDATE budgets SET spent = spent + ? WHERE scope = ?",
                (amount, scope.id),
            )
            cursor.execute("COMMIT")
            return True
        except Exception:
            try:
                cursor.execute("ROLLBACK")
            except sqlite3.OperationalError:
                pass
            raise

    def release(self, scope: BudgetScope, amount: float) -> None:
        """Return a reservation that did not produce an effect."""

        if amount < 0:
            raise ValueError("amount must be non-negative.")
        self._connection.execute(
            "UPDATE budgets SET spent = MAX(0.0, spent - ?) WHERE scope = ?",
            (amount, scope.id),
        )

    def close(self) -> None:
        self._connection.close()
