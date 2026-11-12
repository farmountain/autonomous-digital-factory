"""W6-S13 raw-output capture: persist exact planner output BEFORE any parsing.

Mandatory prerequisite, not an optional log. The pipeline is:

    planner_call -> capture_raw -> persist_immutable -> verify_digest
        -> parsers(raw) -> independent assessment -> normalized validation
        -> evidence record

If persistence or digest verification fails, the run must NOT proceed as an
ordinary valid experiment record.

Note: use adf.evaluation.raw_store.ImmutableRawStore for new artifacts. The
digest-keyed persist_and_verify()/verify_artifact() below are DEPRECATED (Claude
finding B3): they collide on identical outputs and can silently overwrite.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class RawArtifact:
    run_id: str
    arm: str
    spec_digest: str
    model: str
    inference_config: dict[str, Any]
    raw_bytes: bytes
    captured_at_utc: str
    parser_version_legacy: str = ""
    parser_version_hardened: str = ""
    extraction_result_legacy: str = ""
    extraction_result_hardened: str = ""
    normalized_plan_digest: str = ""
    issue_codes: tuple[str, ...] = field(default_factory=tuple)

    def sha256(self) -> str:
        return hashlib.sha256(self.raw_bytes).hexdigest()

    def metadata(self) -> dict[str, Any]:
        data = asdict(self)
        data.pop("raw_bytes", None)
        return data


def capture(
    planner_call: Callable[[], str],
    run_id: str,
    arm: str,
    spec_digest: str,
    model: str,
    inference_config: dict[str, Any],
) -> RawArtifact:
    """Invoke the planner and capture its exact stdout as raw bytes immediately."""
    raw_text = planner_call()
    return RawArtifact(
        run_id=run_id,
        arm=arm,
        spec_digest=spec_digest,
        model=model,
        inference_config=inference_config,
        raw_bytes=raw_text.encode("utf-8"),
        captured_at_utc=datetime.now(UTC).isoformat(),
    )


def persist_and_verify(artifact: RawArtifact, out_dir: Path) -> str:
    """Write the immutable artifact (raw bytes + metadata) and verify the digest.

    Returns the sha256. Raises RuntimeError if persistence or verification fails so
    the caller must not proceed to parsing as an ordinary valid record.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    digest = artifact.sha256()

    raw_path = out_dir / f"{digest}.raw"
    json_path = out_dir / f"{digest}.json"
    raw_path.write_bytes(artifact.raw_bytes)
    json_path.write_text(
        json.dumps(artifact.metadata(), indent=2, sort_keys=True) + "\n"
    )

    on_disk = raw_path.read_bytes()
    if hashlib.sha256(on_disk).hexdigest() != digest:
        raise RuntimeError(
            "raw artifact digest mismatch after persist: not a valid experiment run"
        )
    if not json_path.exists():
        raise RuntimeError("raw artifact metadata missing")
    return digest


def verify_artifact(out_dir: Path, digest: str) -> bool:
    """Independent digest check of a stored raw artifact."""
    raw_path = Path(out_dir) / f"{digest}.raw"
    if not raw_path.exists():
        raise FileNotFoundError(f"raw artifact missing: {raw_path}")
    return hashlib.sha256(raw_path.read_bytes()).hexdigest() == digest
