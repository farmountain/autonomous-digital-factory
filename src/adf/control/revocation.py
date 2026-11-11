"""Approval revocation (W4-V4).

Revocation is checked on every authorization. If the revocation source cannot be
read, authorization fails closed: an unavailable list is not an empty list.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS revocations (
    approval_id TEXT PRIMARY KEY,
    revoked_at TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT ''
)
"""


class RevocationUnavailable(Exception):
    pass


class RevocationStore:
    def __init__(self, path: str | Path = ":memory:") -> None:
        self._connection = sqlite3.connect(str(path))
        self._connection.executescript(SCHEMA)
        self._connection.commit()
        self._available = True

    def revoke(self, approval_id: str, reason: str = "") -> None:
        self._connection.execute(
            "INSERT OR REPLACE INTO revocations VALUES (?, ?, ?)",
            (approval_id, datetime.now(UTC).isoformat(), reason),
        )
        self._connection.commit()

    def is_revoked(self, approval_id: str) -> bool:
        if not self._available:
            raise RevocationUnavailable("Revocation store is unavailable")

        try:
            row = self._connection.execute(
                "SELECT 1 FROM revocations WHERE approval_id = ?", (approval_id,)
            ).fetchone()
        except sqlite3.Error as error:
            raise RevocationUnavailable(str(error)) from error

        return row is not None

    def make_unavailable(self) -> None:
        """Test hook for the fail-closed path."""
        self._connection.close()
        self._available = False

    def close(self) -> None:
        self._connection.close()
