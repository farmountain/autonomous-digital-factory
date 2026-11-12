"""W6-S13 pre-execution prerequisite: frozen pre-registration enforcement.

Fixes the S12 pre-registration integrity FAIL: the frozen artifact must exist,
with a digest, BEFORE any live run, and an experiment run must refuse to start
unless it loads a valid, unmodified pre-registration.

Usage:
    preregistration.freeze(spec, out_path)   # write the frozen artifact (pre-run)
    preregistration.load_and_verify(path)    # must succeed before any live call
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

PREREG_SCHEMA_VERSION = "1.0"


def digest_of(document: dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(document, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def freeze(document: dict[str, Any], out_path: Path) -> Path:
    """Write the frozen artifact, embedding its own digest and freeze timestamp.

    Refuses to overwrite an existing artifact (no silent re-freeze). Callers MUST
    call this before the first live run, commit the file, and separately anchor the
    digest via external_anchor(). The digest covers the envelope (fields +
    frozen_at + schema), so any later modification invalidates verification.
    """
    out_path = Path(out_path)
    if out_path.exists():
        raise FileExistsError(
            f"pre-registration already frozen; do not overwrite: {out_path}"
        )
    if not isinstance(document, dict) or not document:
        raise ValueError("pre-registration must be a non-empty mapping")
    envelope = {
        "schema_version": PREREG_SCHEMA_VERSION,
        "document": document,
        "frozen_at_utc": datetime.now(UTC).isoformat(),
    }
    envelope["digest_sha256"] = digest_of(envelope)
    out_path.write_text(json.dumps(envelope, indent=2, sort_keys=True) + "\n")
    return out_path


def external_anchor(anchor_path: Path) -> str:
    """Read the digest_sha256 from the frozen artifact's own envelope and write it
    as its own committed anchor file (the bare digest in a separate Git object)."""
    anchor_path = Path(anchor_path)
    envelope = json.loads(anchor_path.read_text())
    dig = envelope["digest_sha256"]
    anchor_out = anchor_path.with_suffix(".sha256")
    anchor_out.write_text(dig + "\n")
    return dig


def load_and_verify(path: Path, anchor: str | None = None) -> dict[str, Any]:
    """Load and validate a frozen artifact; optionally cross-check an external
    anchor digest (M7). Raises ValueError on any failure so a caller can refuse to
    start a live run."""
    path = Path(path)
    if not path.exists():
        raise ValueError(f"pre-registration artifact missing: {path}")
    try:
        envelope = json.loads(path.read_text())
    except json.JSONDecodeError as err:
        raise ValueError(f"pre-registration is not valid JSON: {err}") from err
    if not isinstance(envelope, dict):
        raise ValueError("pre-registration envelope must be a JSON object")
    document = envelope.get("document")
    if not isinstance(document, dict) or not document:
        raise ValueError("pre-registration document must be a non-empty mapping")
    stored = envelope.get("digest_sha256")
    if not isinstance(stored, str) or not stored:
        raise ValueError("pre-registration artifact has no digest; refuse to run")
    candidate = {k: v for k, v in envelope.items() if k != "digest_sha256"}
    if digest_of(candidate) != stored:
        raise ValueError("pre-registration artifact was modified; refuse to run")
    if anchor is not None and stored != anchor.strip():
        raise ValueError("pre-registration digest does not match the external anchor")
    return document
