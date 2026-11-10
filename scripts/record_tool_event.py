#!/usr/bin/env python3
"""PostToolUse hook: append a tool event to the evidence log.

Records tool name, time, affected file and result status. It never edits the
agent's files: formatters here would change the diff under audit.
"""

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

EVENTS = Path("evidence/tool_events.jsonl")


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0

    tool_input = payload.get("tool_input", {}) or {}
    event = {
        "timestamp": datetime.now(UTC).isoformat(),
        "tool": payload.get("tool_name", "unknown"),
        "file": tool_input.get("file_path") or tool_input.get("path"),
        "session": payload.get("session_id"),
    }

    EVENTS.parent.mkdir(parents=True, exist_ok=True)
    with EVENTS.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event) + "\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
