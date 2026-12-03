"""Tests for the gate runner itself: timeouts, digests, staleness, merging."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

MODULE_PATH = (
    Path(__file__).resolve().parents[1] / "scripts" / "adf_plan_gate_runner.py"
)
spec = importlib.util.spec_from_file_location("adf_plan_gate_runner", MODULE_PATH)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def record(session_id: str = "W1-D1", *, commit: str = "deadbeef") -> dict:
    output = "1 passed"
    return {
        "session_id": session_id,
        "status": "PASS",
        "commit": commit,
        "acceptance": [
            {
                "id": "AC1",
                "passed": True,
                "skipped": 0,
                "output": output,
                "output_digest": runner._digest(output),
            }
        ],
    }


def test_timeout_is_a_fail_with_a_reason(tmp_path: Path):
    rc, output = runner.run_command("sleep 2", cwd=tmp_path, timeout=1)
    assert rc == 124
    assert "TIMEOUT" in output


def test_digest_tampering_is_detected(tmp_path: Path):
    item = record()
    item["acceptance"][0]["output"] = "tampered"
    path = tmp_path / "W1-D1.json"
    path.write_text(json.dumps(item))
    assert (
        runner.check_evidence("W1-D1", evidence_dir=tmp_path, current_commit="deadbeef")
        == 1
    )


def test_stale_commit_is_rejected_unless_allowed(tmp_path: Path):
    path = tmp_path / "W1-D1.json"
    path.write_text(json.dumps(record(commit="old123")))
    assert (
        runner.check_evidence("W1-D1", evidence_dir=tmp_path, current_commit="new456")
        == 0
    )
    assert (
        runner.check_evidence(
            "W1-D1", evidence_dir=tmp_path, current_commit="new456", strict_commit=True
        )
        == 1
    )
    assert (
        runner.check_evidence(
            "W1-D1",
            evidence_dir=tmp_path,
            current_commit="new456",
            allow_stale_commit=True,
        )
        == 0
    )


def test_vacuous_acceptance_command_is_rejected(tmp_path: Path):
    test_file = tmp_path / "tests" / "test_x.py"
    test_file.parent.mkdir(parents=True)
    test_file.write_text("def test_x():\n    assert True\n")
    session = {
        "id": "W1-D9",
        "test_file": "tests/test_x.py",
        "acceptance": [
            {"id": "AC1", "statement": "vacuous", "verify": "true"},
        ],
    }
    result = runner.run_session(session, cwd=tmp_path)
    assert result["status"] == "FAIL"
    assert result["acceptance"][0]["rejected"] is True


def test_subset_run_preserves_previous_statuses(tmp_path: Path):
    status_file = tmp_path / "status.json"
    reminders = tmp_path / "reminders.md"
    manifest = {
        "sessions": [
            {"id": "W1-D1", "week": "W1", "title": "a", "gates": ["G1"]},
            {"id": "W1-D2", "week": "W1", "title": "b", "gates": ["G2"]},
        ]
    }
    status_file.write_text(
        json.dumps(
            {
                "sessions": [
                    {"id": "W1-D1", "status": "PASS", "reason": ""},
                    {"id": "W1-D2", "status": "PASS", "reason": ""},
                ]
            }
        )
    )
    status = runner.summarise(
        manifest,
        [record("W1-D1")],
        status_file=status_file,
        reminders=reminders,
    )
    assert status["counts"]["PASS"] == 2
    assert status["counts"]["NOT_RUN"] == 0
