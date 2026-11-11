"""Effect ledger with a separate external sink (W4-V3).

Two layers, deliberately:

    sink_steps  — the "external effect" was applied (append-only, one row/step)
    effects     — the effect is CONFIRMED in the control plane

A crash between them leaves the sink ahead of the ledger: that is the
OUTCOME_UNKNOWN case. Recovery reconciles (sink complete -> confirm it) and never
re-applies.

For this controlled SQLite sink both writes can share one transaction
(`record_atomic`). That atomicity is a property of this sink, not of external
systems, which need provider idempotency keys or reconciliation.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS effects (
    key TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    plan_digest TEXT NOT NULL,
    payload TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sink_steps (
    key TEXT NOT NULL,
    step INTEGER NOT NULL,
    applied_at TEXT NOT NULL,
    PRIMARY KEY (key, step)
);
"""


def idempotency_key(run_id: str, task_id: str, plan_digest: str) -> str:
    canonical = f"{run_id}|{task_id}|{plan_digest}"
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class EffectLedger:
    def __init__(self, path: str | Path = ":memory:") -> None:
        self._connection = sqlite3.connect(str(path))
        self._connection.executescript(SCHEMA)
        self._connection.commit()

    # -- sink layer ----------------------------------------------------------

    def apply_step(self, key: str, step: int) -> bool:
        """Apply one step of an effect. Repeated application is a no-op."""
        cursor = self._connection.execute(
            "INSERT OR IGNORE INTO sink_steps VALUES (?, ?, ?)",
            (key, step, datetime.now(UTC).isoformat()),
        )
        self._connection.commit()
        return cursor.rowcount == 1

    def sink_step_count(self, key: str) -> int:
        return self._connection.execute(
            "SELECT COUNT(*) FROM sink_steps WHERE key = ?", (key,)
        ).fetchone()[0]

    # -- confirmation layer --------------------------------------------------

    def confirm(
        self,
        key: str,
        run_id: str,
        task_id: str,
        plan_digest: str,
        payload: dict | None = None,
    ) -> bool:
        cursor = self._connection.execute(
            "INSERT OR IGNORE INTO effects VALUES (?, ?, ?, ?, ?, ?)",
            (
                key,
                run_id,
                task_id,
                plan_digest,
                json.dumps(payload or {}, sort_keys=True),
                datetime.now(UTC).isoformat(),
            ),
        )
        self._connection.commit()
        return cursor.rowcount == 1

    def is_confirmed(self, key: str) -> bool:
        row = self._connection.execute(
            "SELECT 1 FROM effects WHERE key = ?", (key,)
        ).fetchone()
        return row is not None

    # -- atomic path (controlled sink only) ---------------------------------

    def record_atomic(
        self,
        run_id: str,
        task_id: str,
        plan_digest: str,
        payload: dict | None = None,
        steps: int = 1,
    ) -> tuple[dict, bool]:
        key = idempotency_key(run_id, task_id, plan_digest)

        if self.is_confirmed(key):
            return (
                {
                    "key": key,
                    "run_id": run_id,
                    "task_id": task_id,
                    "plan_digest": plan_digest,
                    "payload": payload or {},
                    "created": False,
                },
                False,
            )

        timestamp = datetime.now(UTC).isoformat()

        try:
            for step in range(1, steps + 1):
                self._connection.execute(
                    "INSERT OR IGNORE INTO sink_steps VALUES (?, ?, ?)",
                    (key, step, timestamp),
                )
            self._connection.execute(
                "INSERT INTO effects VALUES (?, ?, ?, ?, ?, ?)",
                (
                    key,
                    run_id,
                    task_id,
                    plan_digest,
                    json.dumps(payload or {}, sort_keys=True),
                    timestamp,
                ),
            )
            self._connection.commit()
        except Exception:
            self._connection.rollback()
            raise

        return (
            {
                "key": key,
                "run_id": run_id,
                "task_id": task_id,
                "plan_digest": plan_digest,
                "payload": payload or {},
                "created": True,
            },
            True,
        )

    # -- compatibility -------------------------------------------------------

    def record(
        self,
        run_id: str,
        task_id: str,
        plan_digest: str,
        payload: dict | None = None,
    ) -> tuple[dict, bool]:
        return self.record_atomic(run_id, task_id, plan_digest, payload)

    def entries(self) -> list[dict]:
        rows = self._connection.execute(
            "SELECT key, run_id, task_id, plan_digest, payload "
            "FROM effects ORDER BY created_at"
        ).fetchall()

        return [
            {
                "key": row[0],
                "run_id": row[1],
                "task_id": row[2],
                "plan_digest": row[3],
                "payload": json.loads(row[4]),
            }
            for row in rows
        ]

    def count(self) -> int:
        return self._connection.execute("SELECT COUNT(*) FROM effects").fetchone()[0]

    def close(self) -> None:
        self._connection.close()
