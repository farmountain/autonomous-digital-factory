"""Idempotent side-effect ledger (Week 4 AC-09).

Every effect is keyed by hash(run_id, task_id, plan_digest). Replaying the same
authorized work returns the original record and does not duplicate the effect.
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
)
"""


def idempotency_key(run_id: str, task_id: str, plan_digest: str) -> str:
    canonical = f"{run_id}|{task_id}|{plan_digest}"
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class EffectLedger:
    def __init__(self, path: str | Path = ":memory:") -> None:
        self._connection = sqlite3.connect(str(path))
        self._connection.execute(SCHEMA)
        self._connection.commit()

    def record(
        self,
        run_id: str,
        task_id: str,
        plan_digest: str,
        payload: dict | None = None,
    ) -> tuple[dict, bool]:
        key = idempotency_key(run_id, task_id, plan_digest)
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
        created = cursor.rowcount == 1
        self._connection.commit()
        row = self._connection.execute(
            "SELECT key, run_id, task_id, plan_digest, payload "
            "FROM effects WHERE key = ?",
            (key,),
        ).fetchone()

        return (
            {
                "key": row[0],
                "run_id": row[1],
                "task_id": row[2],
                "plan_digest": row[3],
                "payload": json.loads(row[4]),
                "created": created,
            },
            created,
        )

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
