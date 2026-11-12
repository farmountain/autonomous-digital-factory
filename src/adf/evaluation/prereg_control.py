"""W6-S13-R2-W3: preregistration v1.1 control (B1/M7).

Adds what R1 kept optional/self-referential:
- schema validation against required fields before freezing,
- explicit lineage to the superseded version (immutable),
- a mandatory external anchor cross-check at execution readiness,
- freeze-before-first-call enforcement boundary (assert_prereg_ready must be called
  by the runner and its anchor read from a separate committed object).
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REQUIRED_TOP_LEVEL = ("objective", "arms", "axes", "acceptance_gates", "sample_design")
PREREG_SCHEMA_VERSION = "2.0"  # v1.1-style: lineage + schema enforcement


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def lineage(previous_path: Path) -> dict[str, str]:
    """Immutable lineage pointer to the superseded artifact."""
    p = Path(previous_path)
    return {"supersedes_path": str(p), "supersedes_sha256": sha256_file(p)}


def freezelineage(
    document: dict[str, Any], out_path: Path, previous_path: Path | None = None
) -> Path:
    """Freeze a schema-validated prereg with optional immutable lineage. Refuses to
    overwrite. The returned artifact embeds its own envelope digest."""
    out_path = Path(out_path)
    if out_path.exists():
        raise FileExistsError(
            f"pre-registration already frozen; do not overwrite: {out_path}"
        )
    missing = [k for k in REQUIRED_TOP_LEVEL if k not in document]
    if missing:
        raise ValueError(f"pre-registration missing required fields: {missing}")
    envelope = {
        "schema_version": PREREG_SCHEMA_VERSION,
        "document": document,
        "lineage": lineage(previous_path) if previous_path is not None else None,
        "frozen_at_utc": datetime.now(UTC).isoformat(),
    }
    envelope["digest_sha256"] = _digest(envelope)
    out_path.write_text(json.dumps(envelope, indent=2, sort_keys=True) + "\n")
    return out_path


def external_anchor(prereg_path: Path, anchor_path: Path) -> str:
    """Write the bare digest to a SEPARATE committed anchor file."""
    prereg_path = Path(prereg_path)
    env = json.loads(prereg_path.read_text())
    dig = env["digest_sha256"]
    Path(anchor_path).write_text(dig + "\n")
    return dig


def _digest(envelope: dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(envelope, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def assert_prereg_ready(prereg_path: Path, anchor_path: Path) -> dict[str, Any]:
    """Execution-readiness gate. Raises on any failure (fail closed):
    schema-level fields, embedded digest, mandatory external anchor match."""
    prereg_path, anchor_path = Path(prereg_path), Path(anchor_path)
    if not prereg_path.exists():
        raise ValueError(f"pre-registration missing: {prereg_path}")
    if not anchor_path.exists():
        raise ValueError(
            f"external anchor missing (must be committed separately): {anchor_path}"
        )
    env = json.loads(prereg_path.read_text())
    stored = env.get("digest_sha256")
    if _digest({k: v for k, v in env.items() if k != "digest_sha256"}) != stored:
        raise ValueError("pre-registration modified; refuse to run")
    doc = env.get("document")
    missing = [k for k in REQUIRED_TOP_LEVEL if k not in (doc or {})]
    if missing:
        raise ValueError(f"pre-registration missing required fields: {missing}")
    anchor = anchor_path.read_text().strip()
    if not anchor or anchor != stored:
        raise ValueError("pre-registration digest does not match the external anchor")
    return doc
