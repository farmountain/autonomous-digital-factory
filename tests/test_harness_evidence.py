import hashlib
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from adf.harness.evidence import (
    EvidenceRecord,
    execute_verification,
    redact_secrets,
    sha256_file,
)


def test_approved_command_passes_and_records_exit_code(tmp_path: Path):
    record = execute_verification(
        ["python", "-c", "print('ok')"],
        task_id="ADF-W3-001",
        output_dir=tmp_path,
    )

    assert record.exit_code == 0
    assert record.status == "PASSED"
    assert "ok" in record.stdout
    assert record.task_id == "ADF-W3-001"


def test_failing_command_is_recorded_as_failed(tmp_path: Path):
    record = execute_verification(
        ["python", "-c", "raise SystemExit(3)"],
        task_id="ADF-W3-001",
        output_dir=tmp_path,
    )

    assert record.exit_code == 3
    assert record.status == "FAILED"


def test_unapproved_executable_is_refused(tmp_path: Path):
    with pytest.raises(ValueError, match="not allowlisted"):
        execute_verification(
            ["sh", "-c", "echo nope"],
            task_id="ADF-W3-001",
            output_dir=tmp_path,
        )


def test_empty_command_is_refused(tmp_path: Path):
    with pytest.raises(ValueError):
        execute_verification([], task_id="ADF-W3-001", output_dir=tmp_path)


def test_task_id_is_required(tmp_path: Path):
    with pytest.raises(ValueError, match="task_id"):
        execute_verification(
            ["python", "-c", "print(1)"],
            task_id="",
            output_dir=tmp_path,
        )


def test_timeout_is_handled_explicitly(tmp_path: Path):
    record = execute_verification(
        ["python", "-c", "import time; time.sleep(5)"],
        task_id="ADF-W3-001",
        output_dir=tmp_path,
        timeout=0.5,
    )

    assert record.exit_code == 124
    assert record.status == "FAILED"
    assert "timeout" in record.stderr.lower()


def test_evidence_file_digest_matches_the_written_file(tmp_path: Path):
    record = execute_verification(
        ["python", "-c", "print('digest')"],
        task_id="ADF-W3-001",
        output_dir=tmp_path,
    )

    path = tmp_path / f"{record.evidence_id}.json"
    assert path.exists()
    assert sha256_file(path) == record.digest

    stored = json.loads(path.read_text())
    assert stored["task_id"] == "ADF-W3-001"
    assert stored["exit_code"] == 0


def test_secrets_are_redacted_from_captured_output(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("ADF_TEST_TOKEN", "super-secret-value")

    record = execute_verification(
        ["python", "-c", "import os; print(os.environ['ADF_TEST_TOKEN'])"],
        task_id="ADF-W3-001",
        output_dir=tmp_path,
    )

    assert "super-secret-value" not in record.stdout
    assert "[REDACTED]" in record.stdout


def test_redact_secrets_replaces_known_values(monkeypatch):
    monkeypatch.setenv("ADF_API_KEY", "abc123")

    assert "abc123" not in redact_secrets("token=abc123 end")
    assert redact_secrets("token=abc123 end") == "token=[REDACTED] end"


def test_record_model_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        EvidenceRecord(
            evidence_id="e1",
            task_id="t1",
            criterion_id="",
            evidence_type="TEST",
            command=["python"],
            exit_code=0,
            status="PASSED",
            stdout="",
            stderr="",
            timestamp="2026-01-01T00:00:00+00:00",
            artifact_ref=None,
            digest="x" * 64,
            verifier="adf-verifier",
            unexpected=True,
        )


def test_digest_is_sha256_of_written_bytes(tmp_path: Path):
    path = tmp_path / "x.json"
    path.write_text("hello")

    assert sha256_file(path) == hashlib.sha256(b"hello").hexdigest()


def test_timeout_with_byte_output_is_decoded(tmp_path: Path, monkeypatch):
    import subprocess as sp

    def fake_run(*args, **kwargs):
        raise sp.TimeoutExpired(cmd=["python"], timeout=1, output=b"partial")

    monkeypatch.setattr("subprocess.run", fake_run)

    record = execute_verification(
        ["python", "-c", "pass"], task_id="T", output_dir=tmp_path, timeout=1
    )

    assert record.exit_code == 124
    assert record.stdout == "partial"
