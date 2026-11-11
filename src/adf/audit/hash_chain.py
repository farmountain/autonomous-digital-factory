"""Append-only hash chain for audit records.

Hashing detects modification, reordering and deletion within the chain. It does
not prove the original event was true, and a privileged attacker could rewrite the
whole chain; independent checkpoints or signing keys are required for that and are
not implemented here. Say so rather than calling the chain tamper-proof.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

GENESIS = "0" * 64


def canonical(payload: dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


@dataclass(frozen=True)
class AuditRecord:
    index: int
    payload: dict[str, Any]
    prev_hash: str
    record_hash: str

    def to_dict(self) -> dict:
        return {
            "index": self.index,
            "payload": self.payload,
            "prev_hash": self.prev_hash,
            "record_hash": self.record_hash,
        }


def compute_hash(index: int, payload: dict, prev_hash: str) -> str:
    material = f"{index}|{prev_hash}|{canonical(payload)}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


@dataclass
class HashChain:
    records: list[AuditRecord] = field(default_factory=list)

    @property
    def head(self) -> str:
        return self.records[-1].record_hash if self.records else GENESIS

    def append(self, payload: dict[str, Any]) -> AuditRecord:
        index = len(self.records)
        prev_hash = self.head
        record = AuditRecord(
            index=index,
            payload=payload,
            prev_hash=prev_hash,
            record_hash=compute_hash(index, payload, prev_hash),
        )
        self.records.append(record)
        return record


def verify(records: list[AuditRecord]) -> list[str]:
    problems: list[str] = []
    previous = GENESIS

    for position, record in enumerate(records):
        if record.index != position:
            problems.append(f"index gap at position {position}: {record.index}")
        if record.prev_hash != previous:
            problems.append(f"chain break at index {record.index}")
        expected = compute_hash(record.index, record.payload, record.prev_hash)
        if expected != record.record_hash:
            problems.append(f"hash mismatch at index {record.index}")
        previous = record.record_hash

    return problems
