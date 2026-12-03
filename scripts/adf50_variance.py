#!/usr/bin/env python3
"""AG-04: variance of ADF-50 plan acceptance over repeated live runs."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adf.cec.live import ClaudeCodeClient  # noqa: E402
from adf.evaluation.benchmark import Arm, build_adf50  # noqa: E402
from adf.evaluation.live_runner import LivePlanRunner  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tasks", type=int, default=20)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--evidence", required=True)
    args = parser.parse_args()

    dataset = build_adf50()
    tasks = dataset.tasks[: args.tasks]
    per_task: dict[str, list[bool]] = {task.task_id: [] for task in tasks}
    costs: list[float] = []

    with tempfile.TemporaryDirectory(prefix="adf50-var-") as workdir:
        runner = LivePlanRunner(
            client=ClaudeCodeClient(allowed_tools="", timeout=180), cwd=Path(workdir)
        )
        for repeat in range(args.repeats):
            for task in tasks:
                outcome = runner(task, arm=Arm.DAG_PLAN)
                per_task[task.task_id].append(outcome.accepted)
                if outcome.cost_usd is not None:
                    costs.append(outcome.cost_usd)
            print(f"repeat {repeat + 1}/{args.repeats} done", flush=True)

    total = sum(len(values) for values in per_task.values())
    successes = sum(sum(values) for values in per_task.values())
    pass_at_5 = sum(1 for values in per_task.values() if any(values)) / len(per_task)
    counts = [sum(values) for values in per_task.values()]
    report = {
        "recorded_at": datetime.now(UTC).isoformat(),
        "dataset": dataset.dataset_id,
        "tasks": args.tasks,
        "repeats": args.repeats,
        "pass_at_1": successes / total if total else 0.0,
        "pass_at_5": pass_at_5,
        "per_task_success_counts": {key: sum(value) for key, value in per_task.items()},
        "spread": {
            "min": min(counts) if counts else 0,
            "max": max(counts) if counts else 0,
            "stdev": statistics.pstdev(counts) if len(counts) > 1 else 0.0,
        },
        "cost_usd": round(sum(costs), 6),
        "model": "deepseek-flash",
        "provenance": runner.provenance,
        "records": runner.records,
    }
    Path(args.evidence).parent.mkdir(parents=True, exist_ok=True)
    Path(args.evidence).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("pass_at_1", "pass_at_5", "cost_usd")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
