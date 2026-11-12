"""W6-S12: cross-category repeatability and comparative evaluation.

Uses the four genuinely distinct category specs from S11 and the two frozen
baseline/candidate prompts from S8. Pre-registered BEFORE execution:

  - runs per category per arm: 3 (beyond the earlier 2; exploratory minimum)
  - stopping rule: stop an arm/category early only on budget or cost cap
  - identical frozen spec, budget (8.0 cost, 3.0 days) and evaluation criteria
    for both arms
  - negative evidence (invalid/inconclusive) stays in the denominator

No generalisation claim: results are reported per category as a directional
signal under a fixed-denominator, fixed-criteria comparison.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

os.environ.setdefault("ADF_TEST_IDENTITY", "1")

from week6_s11_acquire import build_specs  # noqa: E402

from adf.control.live_model import ClaudeCLIClient  # noqa: E402
from adf.control.planner import LivePlanner  # noqa: E402
from adf.planning.delta import canonical_plan_digest  # noqa: E402
from adf.planning.graph import validate_dag  # noqa: E402
from adf.planning.validator import collect_plan_issues  # noqa: E402

OUT = Path("evidence/week6/s12")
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

PRE_REGISTERED = {
    "runs_per_category_per_arm": 3,
    "dataset": "four S11 category specs (distinct digests)",
    "budget": {"cost_usd": 8.0, "duration_days": 3.0},
    "acceptance_criteria": [
        "same frozen spec and criteria for both arms",
        "fixed denominator: every run incl. invalid/inconclusive counts",
        "candidate must not raise issues where baseline is clean",
        "results exploratory, not statistically significant",
    ],
    "stopping_rule": "stop an arm/category only if cost exceeds the budget cap",
}


def run_one(category: str, spec, arm: str, instruction: str, index: int) -> dict:
    run_id = f"S12-{arm}-{category}-{index}"
    planner = LivePlanner(
        ClaudeCLIClient(timeout=180), model=MODEL, instruction=instruction
    )
    outcome = planner.plan(spec, None, None)

    issues: list[str] = []
    valid = False
    task_count = 0
    plan_digest = ""
    if outcome.plan is not None:
        plan = outcome.plan
        task_count = len(plan.tasks)
        plan_digest = canonical_plan_digest(plan)
        try:
            dag = {task.id: list(task.dependencies) for task in plan.tasks}
            validate_dag(dag)
            issues = [
                f"{issue.code}" for issue in collect_plan_issues(plan, spec.criteria)
            ]
            valid = not issues
        except Exception as error:  # noqa: BLE001 - a run failure is data
            issues = [f"{type(error).__name__}: {error}"]

    return {
        "run_id": run_id,
        "arm": arm,
        "category": category,
        "run_index": index,
        "valid": valid,
        "outcome": "VALID"
        if valid
        else ("INCONCLUSIVE" if outcome.error_code else "INVALID"),
        "issue_codes": issues,
        "task_count": task_count,
        "plan_digest": plan_digest,
        "cost_usd": outcome.cost_usd,
        "latency_s": outcome.latency_s,
        "spec_digest": spec.digest,
    }


def aggregate(runs: list[dict]) -> dict:
    n = len(runs)
    valid = sum(1 for r in runs if r["valid"])
    tasks = [r["task_count"] for r in runs]
    costs = [r["cost_usd"] for r in runs if r["cost_usd"] is not None]

    def mean(values):
        return sum(values) / len(values) if values else None

    total_cost = sum(costs) if costs else None
    accepted_tasks = sum(r["task_count"] for r in runs if r["valid"])
    return {
        "runs": n,
        "valid": valid,
        "acceptance_rate": valid / n if n else None,
        "mean_tasks": mean(tasks),
        "mean_cost_usd": mean(costs),
        "total_cost_usd": total_cost,
        "cost_per_accepted_task": (
            total_cost / accepted_tasks
            if total_cost is not None and accepted_tasks
            else None
        ),
        "issue_counts": {
            code: sum(1 for r in runs if code in r["issue_codes"])
            for code in sorted({c for r in runs for c in r["issue_codes"]})
        },
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    specs = build_specs()
    n = PRE_REGISTERED["runs_per_category_per_arm"]
    records: list[dict] = []

    for category, spec in specs.items():
        for index in range(1, n + 1):
            records.append(
                run_one(category, spec, "baseline", BASELINE_INSTRUCTION, index)
            )
            records.append(
                run_one(category, spec, "candidate", CANDIDATE_INSTRUCTION, index)
            )

    (OUT / "records.json").write_text(
        json.dumps(records, indent=2, sort_keys=True) + "\n"
    )

    per_category = {}
    for category, spec in specs.items():
        base = [
            r for r in records if r["category"] == category and r["arm"] == "baseline"
        ]
        cand = [
            r for r in records if r["category"] == category and r["arm"] == "candidate"
        ]
        per_category[category] = {
            "spec_digest": spec.digest,
            "baseline": aggregate(base),
            "candidate": aggregate(cand),
            "candidate_not_worse": (
                (aggregate(cand)["acceptance_rate"] or 0)
                >= (aggregate(base)["acceptance_rate"] or 0)
            ),
        }

    summary = {
        "experiment": "W6-S12",
        "pre_registered": PRE_REGISTERED,
        "model": MODEL,
        "per_category": per_category,
        "cross_category": {
            "categories_where_candidate_not_worse": [
                c for c, d in per_category.items() if d["candidate_not_worse"]
            ],
            "note": (
                "exploratory, n=3 per category per arm; no confidence interval; "
                "improvement not established"
            ),
        },
        "generalization_claimed": False,
        "stopping_rule": PRE_REGISTERED["stopping_rule"],
    }
    (OUT / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n"
    )
    (OUT / "pre-registration.json").write_text(
        json.dumps(PRE_REGISTERED, indent=2, sort_keys=True) + "\n"
    )

    for category, data in per_category.items():
        print(
            f"{category:<38} base={data['baseline']['acceptance_rate']} "
            f"cand={data['candidate']['acceptance_rate']} "
            f"worse={not data['candidate_not_worse']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
