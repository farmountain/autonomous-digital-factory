"""Unit tests for the pilot protocol helpers (no model calls)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "adf_pilot.py"
spec = importlib.util.spec_from_file_location("adf_pilot", MODULE_PATH)
pilot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pilot)

SESSION = "11111111-2222-3333-4444-555555555555"


def write_events(worktree: Path, events: list[dict]) -> None:
    path = worktree / "evidence" / "tool_events.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text("\n".join(json.dumps(item) for item in events) + "\n")


def event(
    tool: str, stamp: str, *, file: str = "", command: str = "", exit_code=None
) -> dict:
    return {
        "timestamp": stamp,
        "session": SESSION,
        "tool": tool,
        "file": file,
        "command": command,
        "exit_code": exit_code,
    }


def test_tdd_red_observed_when_test_then_pytest_then_source(tmp_path: Path):
    write_events(
        tmp_path,
        [
            event("Write", "2026-01-01T10:00:00+00:00", file="tests/test_x.py"),
            event(
                "Bash",
                "2026-01-01T10:01:00+00:00",
                command="python -m pytest -q tests/test_x.py",
                exit_code=1,
            ),
            event("Write", "2026-01-01T10:02:00+00:00", file="src/x.py"),
        ],
    )
    result = pilot.analyze_tdd(tmp_path, SESSION, "tests/test_x.py", "src/x.py")
    assert result["red_observed"] is True
    assert result["test_write"] < result["red_pytest_run"] < result["source_write"]


def test_negative_no_red_run_is_not_accepted(tmp_path: Path):
    write_events(
        tmp_path,
        [
            event("Write", "2026-01-01T10:00:00+00:00", file="tests/test_x.py"),
            event("Write", "2026-01-01T10:01:00+00:00", file="src/x.py"),
        ],
    )
    assert (
        pilot.analyze_tdd(tmp_path, SESSION, "tests/test_x.py", "src/x.py")[
            "red_observed"
        ]
        is False
    )


def test_negative_red_run_after_source_is_not_test_first(tmp_path: Path):
    write_events(
        tmp_path,
        [
            event("Write", "2026-01-01T10:00:00+00:00", file="tests/test_x.py"),
            event("Write", "2026-01-01T10:01:00+00:00", file="src/x.py"),
            event(
                "Bash", "2026-01-01T10:02:00+00:00", command="pytest -q tests/test_x.py"
            ),
        ],
    )
    assert (
        pilot.analyze_tdd(tmp_path, SESSION, "tests/test_x.py", "src/x.py")[
            "red_observed"
        ]
        is False
    )


def test_negative_events_from_another_session_are_ignored(tmp_path: Path):
    write_events(
        tmp_path,
        [
            event("Write", "2026-01-01T10:00:00+00:00", file="tests/test_x.py"),
            {
                "timestamp": "2026-01-01T10:01:00+00:00",
                "session": "other",
                "tool": "Bash",
                "command": "pytest -q tests/test_x.py",
            },
            event("Write", "2026-01-01T10:02:00+00:00", file="src/x.py"),
        ],
    )
    assert (
        pilot.analyze_tdd(tmp_path, SESSION, "tests/test_x.py", "src/x.py")[
            "red_observed"
        ]
        is False
    )


def evidence_file(tmp_path: Path, review_ok: bool = True) -> Path:
    item = {
        "result": {"decision": "ACCEPT"},
        "scope_ok": True,
        "cost_ok": True,
        "tdd": {"red_observed": True},
        "review": {"ok": review_ok},
        "artifact_commit": "abc123",
        "pilot_passed": review_ok,
    }
    path = tmp_path / "pilot.json"
    path.write_text(json.dumps(item))
    return path


def test_verify_evidence_accepts_a_complete_record(tmp_path: Path):
    assert pilot.verify_evidence(evidence_file(tmp_path)) == 0


def test_negative_verify_evidence_rejects_a_missing_review(tmp_path: Path):
    assert pilot.verify_evidence(evidence_file(tmp_path, review_ok=False)) == 1
