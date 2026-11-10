#!/usr/bin/env python3
"""PreToolUse hook: refuse dangerous shell commands (Week 3 section 6).

This is a teaching-grade pattern check, not a security sandbox: shell can evade
regular expressions through variables, aliases, pipes and subprocesses. Real
isolation comes from container permissions and OS-level policy.
"""

import json
import re
import sys

BLOCKED_PATTERNS = [
    r"\bgit\s+push\s+.*--force\b",
    r"\bgit\s+push\s+-f\b",
    r"\brm\s+-rf\s+/",
    r"\brm\s+-rf\s+\.\s*$",
    r"\bkubectl\s+delete\b",
    r"\bterraform\s+apply\b",
    r"\bdocker\s+push\b",
    r"\bhelm\s+upgrade\b",
]


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        print("ADF: Invalid hook input.", file=sys.stderr)
        return 2

    tool_name = payload.get("tool_name", "")
    tool_input = payload.get("tool_input", {})

    if tool_name != "Bash":
        return 0

    command = tool_input.get("command", "")

    if not isinstance(command, str):
        return 2

    for pattern in BLOCKED_PATTERNS:
        if re.search(pattern, command, re.IGNORECASE):
            print(
                "ADF POLICY DENIED: Command requires an approved workflow.",
                file=sys.stderr,
            )
            return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
