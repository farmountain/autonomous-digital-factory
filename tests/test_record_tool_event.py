"""The PostToolUse logger must capture the real Bash exit code."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(payload: dict, cwd: Path) -> dict:
    completed = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "record_tool_event.py")],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        cwd=cwd,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    line = (
        (cwd / "evidence" / "tool_events.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()[-1]
    )
    return json.loads(line)


def test_exit_code_from_exit_code_marker(tmp_path: Path):
    event = run(
        {
            "tool_name": "Bash",
            "tool_input": {"command": "pytest -q"},
            "tool_response": {"stdout": "1 failed\nEXIT_CODE=1", "stderr": ""},
            "session_id": "s",
        },
        tmp_path,
    )
    assert event["exit_code"] == 1


def test_exit_code_from_exit_code_prefix(tmp_path: Path):
    event = run(
        {
            "tool_name": "Bash",
            "tool_input": {"command": "pytest -q"},
            "tool_response": {
                "stdout": "Exit code 2\n\nERROR collecting",
                "stderr": "",
            },
            "session_id": "s",
        },
        tmp_path,
    )
    assert event["exit_code"] == 2


def test_exit_code_from_structured_field(tmp_path: Path):
    event = run(
        {
            "tool_name": "Bash",
            "tool_input": {"command": "pytest -q"},
            "tool_response": {"stdout": "", "exitCode": 3},
            "session_id": "s",
        },
        tmp_path,
    )
    assert event["exit_code"] == 3


def test_exit_code_from_failure_hook_error(tmp_path: Path):
    event = run(
        {
            "hook_event_name": "PostToolUseFailure",
            "tool_name": "Bash",
            "tool_input": {"command": "pytest -q"},
            "error": "Exit code 2",
            "session_id": "s",
        },
        tmp_path,
    )
    assert event["exit_code"] == 2
