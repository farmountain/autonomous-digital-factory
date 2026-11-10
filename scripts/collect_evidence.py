#!/usr/bin/env python3
"""Run an approved verification command and store its evidence record.

Usage:
    python scripts/collect_evidence.py --task ADF-W3-001 \
        --criterion AC-W3-002 -- python -m pytest tests/test_harness_evidence.py -q
"""

import argparse
import sys
from pathlib import Path

from adf.harness.evidence import execute_verification


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Collect ADF verification evidence.")
    parser.add_argument("--task", required=True, help="ADF task id")
    parser.add_argument("--criterion", default="", help="acceptance criterion id")
    parser.add_argument("--type", default="TEST", help="evidence type")
    parser.add_argument("--output", default="evidence", help="evidence directory")
    parser.add_argument("--timeout", type=float, default=300.0)
    parser.add_argument("command", nargs=argparse.REMAINDER)

    args = parser.parse_args(argv)
    command = args.command
    if command and command[0] == "--":
        command = command[1:]

    if not command:
        parser.error("a command is required after --")

    record = execute_verification(
        command,
        task_id=args.task,
        output_dir=Path(args.output),
        criterion_id=args.criterion,
        evidence_type=args.type,
        timeout=args.timeout,
    )

    print(record.model_dump_json(indent=2))
    return 0 if record.status == "PASSED" else 1


if __name__ == "__main__":
    sys.exit(main())
