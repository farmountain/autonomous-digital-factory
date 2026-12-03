#!/usr/bin/env python3
"""Execute ADF-50 through live Claude Code sessions and record the scorecard."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adf.cec.live import ClaudeCodeClient  # noqa: E402
from adf.evaluation.benchmark import Arm, build_adf50, run_benchmark  # noqa: E402
from adf.evaluation.live_runner import LivePlanRunner  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--only", default="", help="comma-separated task ids")
    parser.add_argument("--model", default="")
    parser.add_argument("--anthropic", action="store_true")
    args = parser.parse_args()

    dataset = build_adf50()
    tasks = dataset.tasks[: args.limit]
    if args.only:
        wanted = {item.strip() for item in args.only.split(",") if item.strip()}
        tasks = tuple(task for task in dataset.tasks if task.task_id in wanted)
        if len(tasks) != len(wanted):
            raise SystemExit("unknown task id in --only")
    if len(tasks) != len(dataset.tasks):
        dataset = type(dataset)(dataset.dataset_id, dataset.version, tuple(tasks))

    with tempfile.TemporaryDirectory(prefix="adf50-") as workdir:
        client = ClaudeCodeClient(
            allowed_tools="",
            timeout=180,
            anthropic=args.anthropic,
            model=args.model or None,
        )
        runner = LivePlanRunner(client=client, cwd=Path(workdir))
        scorecard = run_benchmark(dataset, runner, arms=(Arm.DAG_PLAN,))

    report = {
        "recorded_at": datetime.now(UTC).isoformat(),
        "dataset": dataset.dataset_id,
        "version": dataset.version,
        "digest": dataset.digest(),
        "tasks": len(dataset.tasks),
        "scorecard": scorecard.as_dict(),
        "provenance": runner.provenance,
        "records": runner.records,
    }
    Path(args.evidence).parent.mkdir(parents=True, exist_ok=True)
    Path(args.evidence).write_text(json.dumps(report, indent=2), encoding="utf-8")
    arm = scorecard.as_dict()["arms"][0]
    print(
        json.dumps(
            {"n": arm["n"], "accepted": arm["accepted"], "cost": arm["cost_total"]}
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
