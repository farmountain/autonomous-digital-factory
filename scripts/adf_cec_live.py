#!/usr/bin/env python3
"""Run one approved task through the CEC controller and a live Claude Code session."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adf.cec.live import ClaudeCodeClient, LiveExecution, TaskSpec  # noqa: E402

TASK = TaskSpec(
    task_id="CLAUDE-EXEC-1",
    prompt=(
        "You are the ADF implementer subagent. Read "
        "docs/planning/tasks/CLAUDE-EXEC-1.md and implement the task exactly. "
        "You may only edit src/adf/ops/retry.py and tests/plan/test_retry.py. "
        "Run the three acceptance commands listed in the spec. "
        "Do not use network access, do not git commit, push or checkout. Stop when all "
        "three acceptance commands exit 0."
    ),
    acceptance_commands=(
        "python -m pytest -q tests/plan/test_retry.py",
        "ruff check src/adf/ops/retry.py tests/plan/test_retry.py",
        "ruff format --check src/adf/ops/retry.py tests/plan/test_retry.py",
    ),
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cwd", required=True)
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--max-turns", type=int, default=40)
    args = parser.parse_args()

    execution = LiveExecution(spec=TASK, cwd=Path(args.cwd), client=ClaudeCodeClient())
    result = execution.run(max_turns=args.max_turns)
    Path(args.evidence).parent.mkdir(parents=True, exist_ok=True)
    Path(args.evidence).write_text(json.dumps(result, indent=2), encoding="utf-8")

    summary = {k: result[k] for k in ("task_id", "decision", "route", "workflow_state")}
    print(json.dumps(summary))
    for gate in result["gates"]:
        status = "PASS" if gate["passed"] else "FAIL"
        print(status, gate["command"], "|", gate["detail"])
    return 0 if result["decision"] == "ACCEPT" else 1


if __name__ == "__main__":
    raise SystemExit(main())
