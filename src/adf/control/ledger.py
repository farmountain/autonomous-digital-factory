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
CREATE TABLE IF NOT EXISTS task_state (
    run_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    plan_digest TEXT NOT NULL,
    state TEXT NOT NULL,
    steps_applied INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (run_id, task_id, plan_digest)
);
CREATE TABLE IF NOT EXISTS effect_records (
    key TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    plan_digest TEXT NOT NULL,
    state TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    provider_ref TEXT,
    attempts INTEGER NOT NULL DEFAULT 0,
    detail TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS effect_transitions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key TEXT NOT NULL,
    seq INTEGER NOT NULL,
    from_state TEXT NOT NULL,
    to_state TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS task_transitions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    plan_digest TEXT NOT NULL,
    seq INTEGER NOT NULL,
    from_state TEXT NOT NULL,
    to_state TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    attempt_id TEXT NOT NULL DEFAULT '',
    idempotency_key TEXT NOT NULL DEFAULT '',
    evidence_ref TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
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

    # -- execution state ----------------------------------------------------

    def task_state(self, run_id: str, task_id: str, plan_digest: str) -> str | None:
        row = self._connection.execute(
            "SELECT state, steps_applied FROM task_state "
            "WHERE run_id = ? AND task_id = ? AND plan_digest = ?",
            (run_id, task_id, plan_digest),
        ).fetchone()
        return row[0] if row else None

    def save_task_state(
        self,
        run_id: str,
        task_id: str,
        plan_digest: str,
        state: str,
        steps_applied: int,
    ) -> None:
        self._connection.execute(
            "INSERT INTO task_state VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(run_id, task_id, plan_digest) DO UPDATE SET "
            "state = excluded.state, steps_applied = excluded.steps_applied, "
            "updated_at = excluded.updated_at",
            (
                run_id,
                task_id,
                plan_digest,
                state,
                steps_applied,
                datetime.now(UTC).isoformat(),
            ),
        )
        self._connection.commit()

    def record_transition(
        self,
        run_id: str,
        task_id: str,
        plan_digest: str,
        from_state: str,
        to_state: str,
        steps_applied: int,
        reason: str = "",
        attempt_id: str = "",
        idempotency_key: str = "",
        evidence_ref: str = "",
    ) -> None:
        """Persist the new state and its transition atomically."""
        timestamp = datetime.now(UTC).isoformat()
        seq = self._connection.execute(
            "SELECT COUNT(*) FROM task_transitions WHERE run_id = ? AND task_id = ?",
            (run_id, task_id),
        ).fetchone()[0]

        try:
            self._connection.execute(
                "INSERT INTO task_state VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(run_id, task_id, plan_digest) DO UPDATE SET "
                "state = excluded.state, steps_applied = excluded.steps_applied, "
                "updated_at = excluded.updated_at",
                (run_id, task_id, plan_digest, to_state, steps_applied, timestamp),
            )
            self._connection.execute(
                "INSERT INTO task_transitions "
                "(run_id, task_id, plan_digest, seq, from_state, to_state, reason, "
                "attempt_id, idempotency_key, evidence_ref, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    run_id,
                    task_id,
                    plan_digest,
                    seq + 1,
                    from_state,
                    to_state,
                    reason,
                    attempt_id,
                    idempotency_key,
                    evidence_ref,
                    timestamp,
                ),
            )
            self._connection.commit()
        except Exception:
            self._connection.rollback()
            raise

    def append_transition(
        self,
        run_id: str,
        task_id: str,
        plan_digest: str,
        from_state: str,
        to_state: str,
        reason: str = "",
        attempt_id: str = "",
        idempotency_key: str = "",
        evidence_ref: str = "",
    ) -> int:
        seq = self._connection.execute(
            "SELECT COUNT(*) FROM task_transitions WHERE run_id = ? AND task_id = ?",
            (run_id, task_id),
        ).fetchone()[0]
        self._connection.execute(
            "INSERT INTO task_transitions "
            "(run_id, task_id, plan_digest, seq, from_state, to_state, reason, "
            "attempt_id, idempotency_key, evidence_ref, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                run_id,
                task_id,
                plan_digest,
                seq + 1,
                from_state,
                to_state,
                reason,
                attempt_id,
                idempotency_key,
                evidence_ref,
                datetime.now(UTC).isoformat(),
            ),
        )
        self._connection.commit()
        return seq + 1

    def transitions(self, run_id: str) -> list[dict]:
        rows = self._connection.execute(
            "SELECT task_id, plan_digest, seq, from_state, to_state, reason, "
            "attempt_id, idempotency_key, evidence_ref, created_at "
            "FROM task_transitions WHERE run_id = ? ORDER BY id",
            (run_id,),
        ).fetchall()
        return [
            {
                "task_id": row[0],
                "plan_digest": row[1],
                "seq": row[2],
                "from_state": row[3],
                "to_state": row[4],
                "reason": row[5],
                "attempt_id": row[6],
                "idempotency_key": row[7],
                "evidence_ref": row[8],
                "created_at": row[9],
            }
            for row in rows
        ]

    # -- external effect records -------------------------------------------

    def get_effect(self, key: str) -> dict | None:
        row = self._connection.execute(
            "SELECT key, run_id, task_id, plan_digest, state, fingerprint, "
            "provider_ref, attempts, detail FROM effect_records WHERE key = ?",
            (key,),
        ).fetchone()

        if row is None:
            return None

        return {
            "key": row[0],
            "run_id": row[1],
            "task_id": row[2],
            "plan_digest": row[3],
            "state": row[4],
            "fingerprint": row[5],
            "provider_ref": row[6],
            "attempts": row[7],
            "detail": row[8],
        }

    def save_effect(self, record) -> None:
        payload = record if isinstance(record, dict) else record.model_dump()
        self._connection.execute(
            "INSERT INTO effect_records VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET state = excluded.state, "
            "provider_ref = excluded.provider_ref, attempts = excluded.attempts, "
            "detail = excluded.detail, updated_at = excluded.updated_at",
            (
                payload["key"],
                payload["run_id"],
                payload["task_id"],
                payload["plan_digest"],
                payload["state"],
                payload["fingerprint"],
                payload.get("provider_ref"),
                payload.get("attempts", 0),
                payload.get("detail", ""),
                datetime.now(UTC).isoformat(),
            ),
        )
        self._connection.commit()

    def append_effect_transition(
        self, key: str, to_state: str, reason: str = ""
    ) -> None:
        last = self._connection.execute(
            "SELECT to_state FROM effect_transitions WHERE key = ? "
            "ORDER BY id DESC LIMIT 1",
            (key,),
        ).fetchone()
        seq = self._connection.execute(
            "SELECT COUNT(*) FROM effect_transitions WHERE key = ?", (key,)
        ).fetchone()[0]
        self._connection.execute(
            "INSERT INTO effect_transitions "
            "(key, seq, from_state, to_state, reason, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                key,
                seq + 1,
                last[0] if last else "",
                to_state,
                reason,
                datetime.now(UTC).isoformat(),
            ),
        )
        self._connection.commit()

    def effect_transitions(self, key: str) -> list[dict]:
        rows = self._connection.execute(
            "SELECT seq, from_state, to_state, reason, created_at "
            "FROM effect_transitions WHERE key = ? ORDER BY id",
            (key,),
        ).fetchall()
        return [
            {
                "seq": row[0],
                "from_state": row[1],
                "to_state": row[2],
                "reason": row[3],
                "created_at": row[4],
            }
            for row in rows
        ]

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
