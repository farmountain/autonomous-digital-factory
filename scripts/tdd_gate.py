#!/usr/bin/env python3
"""PreToolUse hook: enforce test-first order when ADF_TDD_ENFORCE=1.

A write to src/ is denied until the session has written a test and then run a
pytest command after that test write. This turns "write the test first" from a
prompt request into a mechanical gate, using the hook event log as evidence.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def load_events() -> list[dict]:
    path = Path("evidence/tool_events.jsonl")
    if not path.is_file():
        return []
    events = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return events


def decide(
    path: str, session: str, events: list[dict], *, tracked: bool = False
) -> tuple[bool, str]:
    normalised = path.replace("\\", "/")
    if not normalised or (
        "/src/" not in normalised and not normalised.startswith("src/")
    ):
        return True, ""
    if tracked:
        return True, ""
    mine = [item for item in events if item.get("session") == session]
    test_writes = [
        item["timestamp"]
        for item in mine
        if item.get("tool") in {"Write", "Edit", "MultiEdit"}
        and (
            "/tests/" in str(item.get("file", "")).replace("\\", "/")
            or str(item.get("file", "")).replace("\\", "/").startswith("tests/")
        )
    ]
    if not test_writes:
        return False, "write the test before the source file"
    last_test = max(test_writes)
    red_runs = [
        item["timestamp"]
        for item in mine
        if item.get("tool") == "Bash"
        and "pytest" in str(item.get("command") or "")
        and item.get("timestamp", "") > last_test
    ]
    if not red_runs:
        return False, "run pytest after writing the test and before the source file"
    return True, ""


def is_tracked(path: str) -> bool:
    target = Path(path)
    try:
        relative = target.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return False
    completed = subprocess.run(
        ["git", "ls-files", "--error-unmatch", relative],
        capture_output=True,
        text=True,
        check=False,
    )
    return completed.returncode == 0


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    tool = payload.get("tool_name")
    if tool not in {"Write", "Edit", "MultiEdit"}:
        return 0
    target = str((payload.get("tool_input") or {}).get("file_path") or "")
    allowed, reason = decide(
        target,
        str(payload.get("session_id") or ""),
        load_events(),
        tracked=is_tracked(target),
    )
    if allowed:
        return 0
    print(f"ADF TDD GATE: {reason}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
