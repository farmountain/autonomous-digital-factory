#!/usr/bin/env python3
"""PostToolUse hook: append a tool event to the evidence log.

Records tool name, time, affected file and result status. It never edits the
agent's files: formatters here would change the diff under audit.
"""

import importlib.util
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

EVENTS = Path("evidence/tool_events.jsonl")
GUARD = Path(__file__).with_name("guard_command.py")


def load_policy() -> dict:
    """Read the guard's policy version and digest without executing the hook."""
    try:
        spec = importlib.util.spec_from_file_location("adf_guard_policy", GUARD)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except (AttributeError, ImportError, OSError):
        return {"version": "unknown", "digest": "unknown"}

    return {"version": module.POLICY_VERSION, "digest": module.policy_digest()}


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0

    tool_input = payload.get("tool_input", {}) or {}
    response = payload.get("tool_response") or {}
    output = (
        f"{response.get('stdout') or ''}\n{response.get('stderr') or ''}"
        f"\n{payload.get('error') or ''}"
    )
    codes = re.findall(r"(?:EXIT_CODE=|^Exit code )(\d+)", output, re.MULTILINE)
    exit_code = response.get("exitCode")
    if exit_code is None and codes:
        exit_code = int(codes[-1])
    policy = load_policy()
    event = {
        "exit_code": exit_code,
        "timestamp": datetime.now(UTC).isoformat(),
        "tool": payload.get("tool_name", "unknown"),
        "file": tool_input.get("file_path") or tool_input.get("path"),
        "command": tool_input.get("command"),
        "session": payload.get("session_id"),
        "policy_version": policy["version"],
        "policy_digest": policy["digest"],
    }

    EVENTS.parent.mkdir(parents=True, exist_ok=True)
    with EVENTS.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event) + "\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
