#!/usr/bin/env python3
"""PreToolUse hook: protect the acceptance system from the agent under test.

Denies Write/Edit/MultiEdit to ADF's own control surface: hooks and settings,
the gate runner, the command guard, the plan manifest, the evidence store and
CI workflows. Also denies any path outside the repository root.

This is a policy layer, not an OS sandbox: it exists so a session cannot rewrite
the criteria that judge it.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

PROTECTED_PREFIXES = (
    ".claude/",
    ".github/workflows/",
    "evidence/plan/",
    "docs/evidence/",
)
PROTECTED_FILES = {
    "CLAUDE.md",
    "scripts/adf_plan_gate_runner.py",
    "scripts/guard_command.py",
    "scripts/protect_paths.py",
    "docs/planning/adf-12-week-plan.yaml",
}


def _normalise(path: str, root: Path) -> tuple[str, bool]:
    candidate = Path(path)
    resolved = (
        (root / candidate).resolve()
        if not candidate.is_absolute()
        else candidate.resolve()
    )
    try:
        relative = resolved.relative_to(root.resolve())
    except ValueError:
        return str(resolved), False
    return relative.as_posix(), True


def decide(path: str, root: Path) -> tuple[bool, str]:
    if not path:
        return False, "no target path"
    relative, inside = _normalise(path, root)
    if not inside:
        return False, f"path escapes the repository: {relative}"
    if relative in PROTECTED_FILES:
        return False, f"protected file: {relative}"
    for prefix in PROTECTED_PREFIXES:
        if relative.startswith(prefix):
            return False, f"protected area: {prefix}"
    return True, "allowed"


def record_denial(payload: dict, path: str, reason: str) -> None:
    import re

    session_id = str(payload.get("session_id") or "")
    if not re.fullmatch(
        r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", session_id
    ):
        return
    try:
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "session": payload.get("session_id"),
            "tool": payload.get("tool_name"),
            "file": path,
            "reason": reason,
            "hook": "protect_paths",
        }
        target = Path("evidence/hook_denials.jsonl")
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\n")
    except OSError:
        pass


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        print("ADF PATH PROTECTED: invalid hook input", file=sys.stderr)
        return 2

    tool_input = payload.get("tool_input") or {}
    path = tool_input.get("file_path") or tool_input.get("path") or ""
    if not isinstance(path, str):
        print("ADF PATH PROTECTED: path must be a string", file=sys.stderr)
        return 2

    allowed, reason = decide(path, Path.cwd())
    if allowed:
        return 0

    record_denial(payload, path, reason)
    print(f"ADF PATH PROTECTED: {reason}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
