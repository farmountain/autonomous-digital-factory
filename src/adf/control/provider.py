"""External effect provider contract (W4-V5).

An adapter declares what it can actually do. Nothing is assumed:

- whether the provider supports an idempotency key, and for how long
- what it does with the same key and the same request
- what it does with the same key and a different request
- whether outcomes can be queried, and whether that query is trustworthy

`SubmitStatus.ACKNOWLEDGED` is not business success; `QueryState.EXECUTED` is the
only evidence that the effect exists at the provider.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from enum import StrEnum
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ConfigDict


class SubmitStatus(StrEnum):
    ACKNOWLEDGED = "ACKNOWLEDGED"
    REJECTED = "REJECTED"
    TIMEOUT = "TIMEOUT"
    UNKNOWN = "UNKNOWN"


class QueryState(StrEnum):
    EXECUTED = "EXECUTED"
    NOT_EXECUTED = "NOT_EXECUTED"
    UNKNOWN = "UNKNOWN"


class ProviderCapabilities(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    supports_idempotency_key: bool
    supports_outcome_query: bool
    key_ttl_seconds: int | None = None
    same_key_same_request: str = "deduplicated"
    same_key_different_request: str = "rejected"

    def key_valid_for(self, age_seconds: float) -> bool:
        if self.key_ttl_seconds is None:
            return True
        return age_seconds <= self.key_ttl_seconds


class ProviderReceipt(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    status: SubmitStatus
    provider_ref: str | None = None
    fingerprint: str = ""
    detail: str = ""


class ProviderState(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    state: QueryState
    fingerprint: str | None = None
    provider_ref: str | None = None
    detail: str = ""


class ProviderError(Exception):
    pass


class ProviderUnavailable(ProviderError):
    pass


class ProviderConflict(ProviderError):
    pass


class ExternalProvider(Protocol):
    name: str
    capabilities: ProviderCapabilities

    def submit(self, key: str, fingerprint: str, payload: dict) -> ProviderReceipt: ...

    def query(self, key: str) -> ProviderState: ...


def request_fingerprint(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


SCHEMA = """
CREATE TABLE IF NOT EXISTS provider_effects (
    key TEXT PRIMARY KEY,
    fingerprint TEXT NOT NULL,
    payload TEXT NOT NULL,
    provider_ref TEXT NOT NULL,
    created_at TEXT NOT NULL
)
"""


class SqliteProviderAdapter:
    """Controlled provider with idempotency and queryable outcomes."""

    name = "sqlite-controlled-provider"
    capabilities = ProviderCapabilities(
        supports_idempotency_key=True,
        supports_outcome_query=True,
        key_ttl_seconds=None,
    )

    def __init__(self, path: str | Path = ":memory:") -> None:
        self._connection = sqlite3.connect(str(path))
        self._connection.executescript(SCHEMA)
        self._connection.commit()

    def submit(self, key: str, fingerprint: str, payload: dict) -> ProviderReceipt:
        row = self._connection.execute(
            "SELECT fingerprint, provider_ref FROM provider_effects WHERE key = ?",
            (key,),
        ).fetchone()

        if row is not None:
            if row[0] != fingerprint:
                raise ProviderConflict(
                    f"Key {key[:12]} already used with a different request"
                )
            return ProviderReceipt(
                status=SubmitStatus.ACKNOWLEDGED,
                provider_ref=row[1],
                fingerprint=fingerprint,
                detail="duplicate request, existing effect reused",
            )

        provider_ref = f"PRV-{hashlib.sha256(key.encode()).hexdigest()[:16]}"
        self._connection.execute(
            "INSERT INTO provider_effects VALUES (?, ?, ?, ?, datetime('now'))",
            (key, fingerprint, json.dumps(payload, sort_keys=True), provider_ref),
        )
        self._connection.commit()

        return ProviderReceipt(
            status=SubmitStatus.ACKNOWLEDGED,
            provider_ref=provider_ref,
            fingerprint=fingerprint,
            detail="effect applied",
        )

    def query(self, key: str) -> ProviderState:
        row = self._connection.execute(
            "SELECT fingerprint, provider_ref FROM provider_effects WHERE key = ?",
            (key,),
        ).fetchone()

        if row is None:
            return ProviderState(state=QueryState.NOT_EXECUTED)

        return ProviderState(
            state=QueryState.EXECUTED,
            fingerprint=row[0],
            provider_ref=row[1],
        )

    def effect_count(self) -> int:
        return self._connection.execute(
            "SELECT COUNT(*) FROM provider_effects"
        ).fetchone()[0]

    def close(self) -> None:
        self._connection.close()
