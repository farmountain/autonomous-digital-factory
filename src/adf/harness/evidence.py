"""Deterministic verification evidence collection (Week 3 section 8).

No shell, no unapproved executables, explicit timeout, real exit codes, and a
SHA-256 digest of the record as written. Output is redacted for values whose
variable names look secret.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict

ALLOWED_EXECUTABLES = ("pytest", "ruff", "python", "python3")
SECRET_MARKERS = ("TOKEN", "KEY", "SECRET", "PASSWORD", "CREDENTIAL")
TIMEOUT_EXIT_CODE = 124


class EvidenceRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    evidence_id: str
    task_id: str
    criterion_id: str
    evidence_type: str
    command: list[str]
    exit_code: int
    status: Literal["PASSED", "FAILED"]
    stdout: str
    stderr: str
    timestamp: str
    artifact_ref: str | None
    digest: str
    verifier: str


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)

    return digest.hexdigest()


def _secret_values() -> list[str]:
    return [
        value
        for name, value in os.environ.items()
        if len(value) >= 6 and any(marker in name.upper() for marker in SECRET_MARKERS)
    ]


def redact_secrets(text: str) -> str:
    for value in _secret_values():
        text = text.replace(value, "[REDACTED]")
    return text


def execute_verification(
    command: list[str],
    task_id: str,
    output_dir: Path,
    criterion_id: str = "",
    evidence_type: str = "TEST",
    timeout: float = 300.0,
    verifier: str = "adf-verifier",
) -> EvidenceRecord:
    if not command:
        raise ValueError("An explicit command is required.")

    if command[0] not in ALLOWED_EXECUTABLES:
        raise ValueError(f"Executable {command[0]!r} is not allowlisted.")

    if not task_id.strip():
        raise ValueError("A non-empty task_id is required.")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            shell=False,
        )
        exit_code = result.returncode
        stdout = result.stdout
        stderr = result.stderr
    except subprocess.TimeoutExpired as expired:
        exit_code = TIMEOUT_EXIT_CODE
        stdout = expired.stdout or ""
        stderr = f"timeout after {timeout}s"
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", "replace")

    record = EvidenceRecord(
        evidence_id=str(uuid4()),
        task_id=task_id,
        criterion_id=criterion_id,
        evidence_type=evidence_type,
        command=list(command),
        exit_code=exit_code,
        status="PASSED" if exit_code == 0 else "FAILED",
        stdout=redact_secrets(stdout),
        stderr=redact_secrets(stderr),
        timestamp=datetime.now(UTC).isoformat(),
        artifact_ref=None,
        digest="",
        verifier=verifier,
    )

    evidence_file = output_dir / f"{record.evidence_id}.json"
    payload = record.model_dump()
    payload.pop("digest")
    evidence_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    return record.model_copy(update={"digest": sha256_file(evidence_file)})
