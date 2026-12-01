"""Business event ledger with hash chaining (W9-D4).

Events are append-only and idempotent by event id. Each entry binds the previous
digest, so an edited or reordered history fails verification. External
connectors import through the same idempotent append path.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field


def _digest(prev: str, payload: dict) -> str:
    material = prev + json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class BusinessEvent:
    event_id: str
    tenant_id: str
    event_type: str
    subject_id: str
    occurred_at: str
    source: str
    payload: dict = field(default_factory=dict)
    evidence_ref: str = ""

    def __post_init__(self) -> None:
        if not all(
            (
                self.event_id,
                self.tenant_id,
                self.event_type,
                self.subject_id,
                self.source,
            )
        ):
            raise ValueError("business event is missing a required field")


@dataclass(frozen=True)
class LedgerEntry:
    event: BusinessEvent
    prev_hash: str
    digest: str


class BusinessEventLedger:
    def __init__(self) -> None:
        self._entries: list[LedgerEntry] = []
        self._ids: set[str] = set()

    def append(self, event: BusinessEvent) -> bool:
        if event.event_id in self._ids:
            return False
        prev = self._entries[-1].digest if self._entries else "0" * 64
        digest = _digest(prev, event.__dict__)
        self._entries.append(LedgerEntry(event, prev, digest))
        self._ids.add(event.event_id)
        return True

    def verify(self) -> bool:
        prev = "0" * 64
        for entry in self._entries:
            if entry.prev_hash != prev or entry.digest != _digest(
                prev, entry.event.__dict__
            ):
                return False
            prev = entry.digest
        return True

    def by_subject(self, subject_id: str) -> tuple[BusinessEvent, ...]:
        return tuple(
            entry.event
            for entry in self._entries
            if entry.event.subject_id == subject_id
        )

    def by_tenant(self, tenant_id: str) -> tuple[BusinessEvent, ...]:
        return tuple(
            entry.event for entry in self._entries if entry.event.tenant_id == tenant_id
        )

    @property
    def head(self) -> str:
        return self._entries[-1].digest if self._entries else "0" * 64

    def __len__(self) -> int:
        return len(self._entries)


class ExternalConnector:
    """Imports external business events idempotently."""

    def __init__(self, ledger: BusinessEventLedger, connector_id: str) -> None:
        if not connector_id:
            raise ValueError("connector requires an id")
        self.ledger = ledger
        self.connector_id = connector_id

    def import_event(self, event: BusinessEvent) -> bool:
        if event.source != self.connector_id:
            raise PermissionError("event source does not match this connector")
        return self.ledger.append(event)
