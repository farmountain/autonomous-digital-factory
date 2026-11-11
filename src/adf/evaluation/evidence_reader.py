"""Read-only evidence reader with digest and schema checks.

The reader never writes to the source. It returns the parsed evidence plus its
canonical digest, and it refuses to guess when the schema or a required field is
missing — the caller must produce INCONCLUSIVE.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

REQUIRED_FIELDS = ("schema_version", "run_id", "workflow_id", "tasks", "verification")


class EvidenceError(ValueError):
    pass


@dataclass(frozen=True)
class Evidence:
    payload: dict
    digest: str
    path: str

    @property
    def run_id(self) -> str:
        return str(self.payload.get("run_id", ""))


def canonical_digest(payload: dict) -> str:
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_evidence(path: str | Path) -> Evidence:
    source = Path(path)
    raw = source.read_bytes()
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as error:
        raise EvidenceError(f"evidence is not valid JSON: {error}") from error

    if not isinstance(payload, dict):
        raise EvidenceError("evidence must be a JSON object.")

    missing = [field for field in REQUIRED_FIELDS if field not in payload]
    if missing:
        raise EvidenceError(f"missing required evidence fields: {missing}")

    return Evidence(payload=payload, digest=canonical_digest(payload), path=str(source))


def verify_digest(evidence: Evidence, expected: str) -> None:
    if evidence.digest != expected:
        raise EvidenceError(
            f"evidence digest mismatch: expected {expected}, got {evidence.digest}"
        )
