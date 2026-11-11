"""Audit store: append-only JSONL of chain records plus a verifier.

The store appends; it never rewrites. Verification reports missing, reordered or
modified records, and a coverage report compares required actions against the
actions actually recorded.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from adf.audit.hash_chain import AuditRecord, HashChain, verify

REQUIRED_ACTIONS = frozenset(
    {
        "tool.denied",
        "policy.decision",
        "approval.granted",
        "effect.submitted",
        "effect.reconciled",
        "verification.completed",
        "release.decision",
        "incident.opened",
        "credential.revoked",
    }
)


@dataclass
class AuditStore:
    path: Path
    chain: HashChain = field(default_factory=HashChain)

    def __post_init__(self) -> None:
        self.path = Path(self.path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Resume the chain from disk: restarting a process must not start a
        # second chain over the same append-only file.
        self.chain.records = self.load()

    def append(self, action: str, **fields: object) -> AuditRecord:
        payload = {"action": action, **fields}
        record = self.chain.append(payload)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record.to_dict(), sort_keys=True) + "\n")
        return record

    def load(self) -> list[AuditRecord]:
        if not self.path.exists():
            return []
        records = []
        for line in self.path.read_text().splitlines():
            data = json.loads(line)
            records.append(
                AuditRecord(
                    index=data["index"],
                    payload=data["payload"],
                    prev_hash=data["prev_hash"],
                    record_hash=data["record_hash"],
                )
            )
        return records

    def verify(self) -> list[str]:
        return verify(self.load())


def coverage(
    records: list[AuditRecord], required: frozenset[str] = REQUIRED_ACTIONS
) -> dict:
    seen = {record.payload.get("action") for record in records}
    missing = sorted(required - seen)
    return {
        "required": sorted(required),
        "recorded": sorted(action for action in seen if action),
        "missing": missing,
        "complete": not missing,
    }
