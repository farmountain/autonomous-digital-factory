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

    The digest is computed over the envelope (fields + frozen_at + schema), so any
    later modification invalidates verification. Callers MUST call this before the
    first live run and commit the file.
    """
    out_path = Path(out_path)
    envelope = {
        "schema_version": PREREG_SCHEMA_VERSION,
        "document": document,
        "frozen_at_utc": datetime.now(UTC).isoformat(),
    }
    envelope["digest_sha256"] = digest_of(envelope)
    out_path.write_text(json.dumps(envelope, indent=2, sort_keys=True) + "\n")
    return out_path


def load_and_verify(path: Path) -> dict[str, Any]:
    """Load a frozen artifact and reject it if the digest does not match.

    Raises ValueError on missing, malformed, or modified pre-registration so a
    caller can refuse to start a live run.
    """
    path = Path(path)
    if not path.exists():
        raise ValueError(f"pre-registration artifact missing: {path}")
    envelope = json.loads(path.read_text())
    stored = envelope.get("digest_sha256")
    if not stored:
        raise ValueError("pre-registration artifact has no digest; refuse to run")
    candidate = {k: v for k, v in envelope.items() if k != "digest_sha256"}
    if digest_of(candidate) != stored:
        raise ValueError("pre-registration artifact was modified; refuse to run")
    return envelope["document"]
