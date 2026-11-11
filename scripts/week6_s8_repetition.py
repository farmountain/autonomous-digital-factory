"""W6-S8: reproducible baseline-vs-candidate comparison, N paired runs/arm.

Frozen: baseline and candidate prompts (from S7, final fixed harness), planner
model (deepseek-flash), client, spec, and the independent evaluator.

Every run gets a unique id and a full record. The 12-case ADF-10 dataset is
committed provenance used to select the focus; it is NOT replayed as 24 separate
planner jobs, which is documented as an exclusion. The comparison is per-arm
acceptance (valid plan / runs), tasks, cost-per-accepted-task, with mean/sigma
per arm and a paired difference. n=5 per arm is an exploratory minimum, reported
as not statistically significant.
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path

os.environ.setdefault("ADF_TEST_IDENTITY", "1")

from week4_capstone import build_specification  # noqa: E402

from adf.control.live_model import ClaudeCLIClient  # noqa: E402
from adf.control.planner import LivePlanner  # noqa: E402
from adf.evaluation.models import EVALUATOR_VERSION  # noqa: E402
from adf.planning.delta import canonical_plan_digest  # noqa: E402
from adf.planning.graph import validate_dag  # noqa: E402
from adf.planning.validator import collect_plan_issues  # noqa: E402

OUT = Path("evidence/week6/s8")
N_RUNS = int(os.environ.get("W6_S8_N", "5"))
MODEL = os.environ.get("ADF_PLANNER_MODEL", "deepseek-flash")

BASELINE_INSTRUCTION = (
    "Return a valid plan satisfying every frozen requirement and criterion. "
    "Do not drop or weaken any requirement."
)
CANDIDATE_INSTRUCTION = (
    "Return a valid plan satisfying every frozen requirement and criterion. "
    "Before writing the plan, explicitly list each task's upstream dependencies "
    "and confirm none reference an undeclared task; then produce the plan. "
    "Do not drop or weaken any requirement."
)

FROZEN = {
    "baseline_prompt": BASELINE_INSTRUCTION,
    "candidate_prompt": CANDIDATE_INSTRUCTION,
    "model": MODEL,
    "evaluator_version": EVALUATOR_VERSION,
    "spec": "expense_management (build_specification)",
    "spec_digest": build_specification().digest,
}


def run_arm_once(arm: str, index: int, instruction: str) -> dict:
    run_id = f"{arm}-{index:02d}-{datetime.now(UTC).strftime('%H%M%S')}"
    client = ClaudeCLIClient(timeout=150)
    planner = LivePlanner(client, model=MODEL, instruction=instruction)
    spec = build_specification()
    outcome = planner.plan(spec, None, None)
    started = datetime.now(UTC).isoformat()

    issues: list[str] = []
    valid = False
    task_count = 0
    plan_digest = ""
    dag_nodes = 0

    if outcome.plan is not None:
        plan = outcome.plan
        task_count = len(plan.tasks)
        plan_digest = canonical_plan_digest(plan)
        try:
            dag = {task.id: list(task.dependencies) for task in plan.tasks}
            graph = validate_dag(dag)
            dag_nodes = graph.number_of_nodes()
            issues = [
                f"{issue.code}" for issue in collect_plan_issues(plan, spec.criteria)
            ]
            valid = not issues
        except Exception as error:  # noqa: BLE001 - recorded as a failure
            issues = [f"{type(error).__name__}: {error}"]

    return {
        "run_id": run_id,
        "arm": arm,
        "run_index": index,
        "started_at": started,
        "outcome": "valid" if valid else "invalid",
        "valid": valid,
        "plan_digest": plan_digest,
        "task_count": task_count,
        "dag_nodes": dag_nodes,
        "issue_codes": issues,
        "cost_usd": outcome.cost_usd,
        "latency_s": outcome.latency_s,
        "error_code": outcome.error_code,
        "included_in_verdict": True,
    }


def aggregate(records: list[dict]) -> dict:
    n = len(records)
    valid = sum(1 for r in records if r["valid"])
    tasks = [r["task_count"] for r in records]
    costs = [r["cost_usd"] for r in records if r["cost_usd"] is not None]

    def mean(values):
        return sum(values) / len(values) if values else None

    def sigma(values):
        if len(values) < 2:
            return None
        mu = mean(values)
        return (sum((v - mu) ** 2 for v in values) / (len(values) - 1)) ** 0.5

    cost_per_accepted = None
    accepted_tasks = sum(r["task_count"] for r in records if r["valid"])
    total_cost = sum(costs) if costs else None
    if total_cost is not None and accepted_tasks:
        cost_per_accepted = total_cost / accepted_tasks

    return {
        "runs": n,
        "accepted": valid,
        "acceptance_rate": valid / n if n else None,
        "mean_tasks": mean(tasks),
        "std_tasks": sigma(tasks),
        "mean_cost_usd": mean(costs),
        "std_cost_usd": sigma(costs),
        "total_cost_usd": total_cost,
        "cost_per_accepted_task": cost_per_accepted,
        "issue_code_counts": _counts([c for r in records for c in r["issue_codes"]]),
    }


def _counts(items):
    counts = {}
    for item in items:
        counts[item] = counts.get(item, 0) + 1
    return dict(sorted(counts.items()))


def compare(baseline: dict, candidate: dict) -> dict:
    gates = []
    if baseline["acceptance_rate"] == 1.0 and candidate["acceptance_rate"] < 1.0:
        gates.append("candidate lost acceptance vs a fully-valid baseline")
    if candidate["issue_code_counts"]:
        gates.append(f"candidate raised issues: {candidate['issue_code_counts']}")
    return {
        "candidate_introduced_invalid": bool(gates),
        "gates": gates,
        "mean_cost_delta_usd": (
            None
            if baseline["mean_cost_usd"] is None or candidate["mean_cost_usd"] is None
            else candidate["mean_cost_usd"] - baseline["mean_cost_usd"]
        ),
        "mean_task_delta": (
            None
            if baseline["mean_tasks"] is None or candidate["mean_tasks"] is None
            else candidate["mean_tasks"] - baseline["mean_tasks"]
        ),
        "note": (
            "exploratory, n=5 per arm; no confidence interval; not statistically "
            "significant"
        ),
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    records: list[dict] = []

    for index in range(1, N_RUNS + 1):
        records.append(run_arm_once("baseline", index, BASELINE_INSTRUCTION))
        records.append(run_arm_once("candidate", index, CANDIDATE_INSTRUCTION))

    baseline_records = [r for r in records if r["arm"] == "baseline"]
    candidate_records = [r for r in records if r["arm"] == "candidate"]
    summary = {
        "experiment": "W6-S8",
        "frozen": FROZEN,
        "runs_per_arm": N_RUNS,
        "dataset_exclusion": (
            "ADF-10 (12 committed fault cases) is provenance used to choose the "
            "hypothesis scope; the 12 cases were not replayed as 24 separate "
            "planner jobs, so they are not evaluation cases in this experiment"
        ),
        "baseline": aggregate(baseline_records),
        "candidate": aggregate(candidate_records),
        "comparison": compare(
            aggregate(baseline_records), aggregate(candidate_records)
        ),
    }
    (OUT / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n"
    )
    (OUT / "records.json").write_text(
        json.dumps(records, indent=2, sort_keys=True) + "\n"
    )

    print(
        "baseline:",
        summary["baseline"]["acceptance_rate"],
        "tasks",
        summary["baseline"]["mean_tasks"],
        "cost",
        summary["baseline"]["mean_cost_usd"],
    )
    print(
        "candidate:",
        summary["candidate"]["acceptance_rate"],
        "tasks",
        summary["candidate"]["mean_tasks"],
        "cost",
        summary["candidate"]["mean_cost_usd"],
    )
    print("gates:", summary["comparison"]["gates"] or "none")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
