"""Cross-system Memory Contract (W6-D4).

The contract is deliberately small: put, get, query, digest. Retrieval is a
structured filter (kind + scope) followed by an optional lexical filter; it is
never "top-k vector similarity" alone. Every hit carries its record digest so a
consumer can verify what it received.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Protocol

from adf.memory.models import MemoryKind, MemoryRecord


def record_digest(record: MemoryRecord) -> str:
    material = json.dumps(
        {
            "memory_id": record.memory_id,
            "kind": record.kind.value,
            "content": record.content,
            "scope": record.scope,
            "source": record.source,
            "evidence_refs": list(record.evidence_refs),
            "preconditions": list(record.preconditions),
            "verification": list(record.verification),
            "status": record.status.value,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:32]


@dataclass(frozen=True)
class MemoryQuery:
    scope: str
    kind: MemoryKind | None = None
    contains: str = ""
    limit: int = 10

    def __post_init__(self) -> None:
        if not self.scope:
            raise ValueError("query scope is required")
        if self.limit < 1:
            raise ValueError("limit must be positive")


@dataclass(frozen=True)
class MemoryHit:
    record: MemoryRecord
    digest: str


class MemoryBackend(Protocol):
    def put(self, record: MemoryRecord) -> MemoryHit: ...

    def get(self, memory_id: str) -> MemoryHit | None: ...

    def query(self, query: MemoryQuery) -> tuple[MemoryHit, ...]: ...

    def digest(self) -> str: ...


class InMemoryBackend:
    """Reference backend used by the contract tests; not HipCortex itself."""

    def __init__(self) -> None:
        self._records: dict[str, MemoryHit] = {}

    def put(self, record: MemoryRecord) -> MemoryHit:
        hit = MemoryHit(record=record, digest=record_digest(record))
        self._records[record.memory_id] = hit
        return hit

    def get(self, memory_id: str) -> MemoryHit | None:
        return self._records.get(memory_id)

    def query(self, query: MemoryQuery) -> tuple[MemoryHit, ...]:
        hits = [
            hit
            for hit in self._records.values()
            if hit.record.scope == query.scope
            and (query.kind is None or hit.record.kind is query.kind)
            and (
                not query.contains
                or query.contains.lower() in hit.record.content.lower()
            )
        ]
        hits.sort(key=lambda hit: hit.record.memory_id)
        return tuple(hits[: query.limit])

    def digest(self) -> str:
        material = "|".join(
            f"{hit.record.memory_id}:{hit.digest}"
            for hit in sorted(self._records.values(), key=lambda h: h.record.memory_id)
        )
        return hashlib.sha256(material.encode("utf-8")).hexdigest()[:32]
