"""B-EXT-1 Deployment Readiness — audit export adapter (offline contract).

BytePlus audit / access-log export to a SEPARATELY controlled destination has no
Terraform resource (verified). This adapter is the first-class component that
exports and verifies audit coverage, with a tamper-evident trail.

Provider interface (real api at provisioning / offline fake here):
    provider.list_audit_events(since) -> list[dict]
    provider.export_events(events, dest_type) -> export_ref
    provider.verify_export(export_ref) -> int   # count of readable exported events
"""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from typing import Protocol

from adf.integration.adapters.base import Operation


class AuditProvider(Protocol):
    def list_audit_events(self, since: str = "") -> list[dict]: ...

    def export_events(self, events: list[dict], dest_type: str) -> str: ...

    def verify_export(self, export_ref: str) -> int: ...


@dataclass
class AuditAdapter:
    provider: AuditProvider
    dest_type: str = "separate-bucket"  # a separately controlled destination

    def export_coverage(self) -> Operation:
        op = Operation(
            id=secrets.token_hex(6),
            action="audit.export",
            target=self.dest_type,
            after={},
        )
        events = self.provider.list_audit_events()
        if not events:
            op.after = {"exported": 0, "verified": True}
            op.verified = True
            return op
        ref = self.provider.export_events(events, self.dest_type)
        op.after = {"export_ref": ref, "exported": len(events)}
        op.verified = self.provider.verify_export(ref) == len(events)
        return op


def tamper_evidence(events: list[dict], header: str = "ADF-AUDIT") -> str:
    """Tamper-evident hash over the exported event sequence (append-only proof)."""
    h = hashlib.sha256(header.encode()).hexdigest()
    for ev in sorted(events, key=lambda e: e.get("seq", 0)):
        h = hashlib.sha256((h + repr(ev)).encode()).hexdigest()
    return h
