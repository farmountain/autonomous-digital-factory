"""HipCortex adapter surface (W6-D4).

The adapter speaks only the Memory Contract. A local reference backend is
provided so the contract is executable here; the real HipCortex process is
EXTERNAL and is NOT VALIDATED by this module. Callers must not treat a local
contract pass as evidence that HipCortex was integrated.
"""

from __future__ import annotations

from dataclasses import dataclass

from adf.memory.contract import (
    InMemoryBackend,
    MemoryBackend,
    MemoryHit,
    MemoryQuery,
    record_digest,
)
from adf.memory.models import MemoryKind, MemoryRecord, MemoryStore, PromotionEvidence

EXTERNAL_HIPCORTEX_VALIDATED = False


@dataclass
class HipCortexAdapter:
    backend: MemoryBackend

    def publish(self, record: MemoryRecord) -> MemoryHit:
        hit = self.backend.put(record)
        if hit.digest != record_digest(record):
            raise ValueError("backend returned a digest that does not bind the record")
        return hit

    def fetch(self, memory_id: str) -> MemoryHit | None:
        return self.backend.get(memory_id)

    def retrieve(self, query: MemoryQuery) -> tuple[MemoryHit, ...]:
        return self.backend.query(query)

    def import_into(self, store: MemoryStore, memory_id: str) -> MemoryRecord:
        hit = self.backend.get(memory_id)
        if hit is None:
            raise KeyError(memory_id)
        record = hit.record
        if record.kind is MemoryKind.EPISODIC and not record.evidence_refs:
            raise ValueError("imported episodic memory lost its evidence references")
        return store.add(record)

    def promote_remote(
        self,
        store: MemoryStore,
        memory_id: str,
        evidence: tuple[PromotionEvidence, ...],
    ) -> MemoryHit:
        promoted = store.promote(memory_id, evidence)
        return self.publish(promoted)

    def digest(self) -> str:
        return self.backend.digest()


def local_reference_adapter() -> HipCortexAdapter:
    """Contract-conformance adapter for local tests; NOT a HipCortex client."""
    return HipCortexAdapter(backend=InMemoryBackend())
