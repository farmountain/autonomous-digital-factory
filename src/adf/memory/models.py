"""Memory taxonomy and promotion gate (W6-D3).

Three kinds, three different admission rules:

- episodic: a real experience; must cite at least one evidence reference;
- semantic: knowledge; must declare its source and the scope it is valid in;
- procedural: a skill; must declare preconditions and how it is verified.

Nothing becomes ACTIVE without verified evidence in the same scope. Deprecated
records are retained, never deleted: failed experience is still experience.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum


class MemoryKind(StrEnum):
    EPISODIC = "episodic"
    SEMANTIC = "semantic"
    PROCEDURAL = "procedural"


class MemoryStatus(StrEnum):
    CANDIDATE = "CANDIDATE"
    ACTIVE = "ACTIVE"
    DEPRECATED = "DEPRECATED"


@dataclass(frozen=True)
class MemoryRecord:
    memory_id: str
    kind: MemoryKind
    content: str
    scope: str
    source: str = ""
    evidence_refs: tuple[str, ...] = ()
    preconditions: tuple[str, ...] = ()
    verification: tuple[str, ...] = ()
    status: MemoryStatus = MemoryStatus.CANDIDATE

    def __post_init__(self) -> None:
        if not self.memory_id or not self.scope or not self.content:
            raise ValueError("memory_id, scope and content are required")
        if self.kind is MemoryKind.EPISODIC and not self.evidence_refs:
            raise ValueError("episodic memory must cite evidence references")
        if self.kind is MemoryKind.SEMANTIC and not self.source:
            raise ValueError("semantic memory must declare a source")
        if self.kind is MemoryKind.PROCEDURAL:
            if not self.preconditions or not self.verification:
                raise ValueError(
                    "procedural memory needs preconditions and verification"
                )


@dataclass(frozen=True)
class PromotionEvidence:
    evidence_id: str
    verified: bool
    scope: str


class PromotionDenied(PermissionError):
    pass


class MemoryStore:
    def __init__(self) -> None:
        self._records: dict[str, MemoryRecord] = {}

    def add(self, record: MemoryRecord) -> MemoryRecord:
        if record.memory_id in self._records:
            raise ValueError(f"memory {record.memory_id} already exists")
        self._records[record.memory_id] = record
        return record

    def get(self, memory_id: str) -> MemoryRecord:
        return self._records[memory_id]

    def all(self) -> tuple[MemoryRecord, ...]:
        return tuple(self._records.values())

    def active(self, *, kind: MemoryKind | None = None, scope: str | None = None):
        return tuple(
            record
            for record in self._records.values()
            if record.status is MemoryStatus.ACTIVE
            and (kind is None or record.kind is kind)
            and (scope is None or record.scope == scope)
        )

    def promote(
        self, memory_id: str, evidence: tuple[PromotionEvidence, ...]
    ) -> MemoryRecord:
        record = self._records[memory_id]
        if record.status is not MemoryStatus.CANDIDATE:
            raise PromotionDenied(f"{memory_id} is {record.status.value}")
        if not evidence:
            raise PromotionDenied("promotion requires verified evidence")
        if any(item.scope != record.scope for item in evidence):
            raise PromotionDenied("evidence scope does not match memory scope")
        verified = {item.evidence_id for item in evidence if item.verified}
        missing = set(record.evidence_refs) - verified
        if missing:
            raise PromotionDenied(f"unverified evidence references: {sorted(missing)}")
        promoted = replace(record, status=MemoryStatus.ACTIVE)
        self._records[memory_id] = promoted
        return promoted

    def deprecate(self, memory_id: str, *, reason: str) -> MemoryRecord:
        if not reason.strip():
            raise ValueError("deprecation requires a reason")
        record = self._records[memory_id]
        deprecated = replace(record, status=MemoryStatus.DEPRECATED)
        self._records[memory_id] = deprecated
        return deprecated
