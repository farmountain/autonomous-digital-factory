"""Isolated single-tenant evaluation store.

Insert-only: a result for the same (evidence digest, evaluator version) is
idempotent, and a later evaluation cannot silently overwrite an earlier one.
This is a single-tenant experimental boundary, not a multi-tenant claim.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from adf.evaluation.models import EvaluationResult

SCHEMA = """
CREATE TABLE IF NOT EXISTS evaluations (
    evaluation_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    workflow_id TEXT NOT NULL,
    evidence_digest TEXT NOT NULL,
    evaluator_version TEXT NOT NULL,
    status TEXT NOT NULL,
    payload TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT ''
);
"""


class EvaluationStore:
    def __init__(self, path: str | Path = ":memory:") -> None:
        self.path = str(path)
        self._connection = sqlite3.connect(self.path, check_same_thread=False)
        self._connection.executescript(SCHEMA)
        self._connection.commit()

    def save(self, result: EvaluationResult) -> bool:
        """Return True when stored, False when an identical evaluation exists."""

        cursor = self._connection.execute(
            "INSERT OR IGNORE INTO evaluations "
            "(evaluation_id, run_id, workflow_id, evidence_digest, "
            " evaluator_version, status, payload, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                result.evaluation_id,
                result.run_id,
                result.workflow_id,
                result.evidence_digest,
                result.evaluator_version,
                result.status.value,
                json.dumps(result.as_dict(), sort_keys=True),
                result.evaluated_at,
            ),
        )
        self._connection.commit()
        return cursor.rowcount == 1

    def get(self, evaluation_id: str) -> dict | None:
        row = self._connection.execute(
            "SELECT payload FROM evaluations WHERE evaluation_id = ?", (evaluation_id,)
        ).fetchone()
        return json.loads(row[0]) if row else None

    def run_results(self, run_id: str) -> list[dict]:
        rows = self._connection.execute(
            "SELECT payload FROM evaluations WHERE run_id = ? ORDER BY evaluation_id",
            (run_id,),
        ).fetchall()
        return [json.loads(row[0]) for row in rows]

    def count(self) -> int:
        return int(
            self._connection.execute("SELECT COUNT(*) FROM evaluations").fetchone()[0]
        )

    def close(self) -> None:
        self._connection.close()
