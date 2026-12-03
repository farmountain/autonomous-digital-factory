"""Tests for the TDD enforcement hook (mechanical test-first gate)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "tdd_gate.py"
spec = importlib.util.spec_from_file_location("tdd_gate", MODULE_PATH)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)

SESSION = "s1"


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


def test_source_write_before_any_test_is_denied():
    allowed, reason = gate.decide("/w/src/x.py", SESSION, [])
    assert allowed is False
    assert "write the test" in reason


def test_source_write_before_red_run_is_denied():
    events = [event("Write", "2026-01-01T10:00:00+00:00", file="/w/tests/test_x.py")]
    allowed, reason = gate.decide("/w/src/x.py", SESSION, events)
    assert allowed is False
    assert "run pytest" in reason


def test_source_write_after_red_run_is_allowed():
    events = [
        event("Write", "2026-01-01T10:00:00+00:00", file="/w/tests/test_x.py"),
        event(
            "Bash",
            "2026-01-01T10:01:00+00:00",
            command="python -m pytest -q",
            exit_code=1,
        ),
    ]
    assert gate.decide("/w/src/x.py", SESSION, events) == (True, "")


def test_negative_events_from_another_session_do_not_count():
    events = [
        {
            "timestamp": "2026-01-01T10:00:00+00:00",
            "session": "other",
            "tool": "Write",
            "file": "/w/tests/test_x.py",
        },
        {
            "timestamp": "2026-01-01T10:01:00+00:00",
            "session": "other",
            "tool": "Bash",
            "command": "pytest",
        },
    ]
    assert gate.decide("/w/src/x.py", SESSION, events)[0] is False


def test_non_source_paths_are_not_gated():
    assert gate.decide("/w/tests/test_x.py", SESSION, []) == (True, "")
    assert gate.decide("/w/docs/x.md", SESSION, []) == (True, "")


def test_new_source_is_gated_even_with_no_events():
    assert gate.decide("/w/src/new.py", SESSION, [])[0] is False


def test_passing_pytest_is_not_a_red_run():
    events = [
        event("Write", "2026-01-01T10:00:00+00:00", file="/w/tests/test_x.py"),
        event(
            "Bash",
            "2026-01-01T10:01:00+00:00",
            command="pytest -q",
            exit_code=0,
        ),
    ]
    allowed, reason = gate.decide("/w/src/x.py", SESSION, events)
    assert allowed is False
    assert "did not fail" in reason


def test_missing_exit_code_is_not_accepted_as_red():
    events = [
        event("Write", "2026-01-01T10:00:00+00:00", file="/w/tests/test_x.py"),
        event("Bash", "2026-01-01T10:01:00+00:00", command="pytest -q"),
    ]
    assert gate.decide("/w/src/x.py", SESSION, events)[0] is False


def test_relative_test_path_is_recognised():
    events = [
        event("Write", "2026-01-01T10:00:00+00:00", file="tests/test_x.py"),
        event(
            "Bash",
            "2026-01-01T10:01:00+00:00",
            command="pytest -q tests/test_x.py",
            exit_code=1,
        ),
        event("Write", "2026-01-01T10:02:00+00:00", file="src/x.py"),
    ]
    # decide() operates on absolute source paths; relative test writes must still count
    assert gate.decide("/w/src/x.py", SESSION, events) == (True, "")
