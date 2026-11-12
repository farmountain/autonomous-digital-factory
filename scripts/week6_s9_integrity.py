"""W6-S9: evaluation integrity — formula reconciliation, gate separation,
VALID/INVALID/INCONCLUSIVE outcomes, and a category-evidence inventory.

No new live calls: the reviewer's instruction is to test generalization, not to
repeat the same task. Generalization is NOT DEMONSTRATED because only one task
category has genuine planner-run evidence, and this module proves that from the
committed records rather than inventing benchmark categories.
"""

from __future__ import annotations

import json
from pathlib import Path

OUT = Path("evidence/week6/s9")
S8_RECORDS = Path("evidence/week6/s8/records.json")


def reconcile_cost_per_accepted(records: list[dict]) -> dict:
    """Publish the exact formula and reproduce it from the ten S8 run records.

    acceptance_rule: a run counts when it validated clean (DAG + plan issues).
    accepted_tasks  = sum(task_count) over VALID runs only.
    cost_per_accepted = total_arm_estimated_cost / accepted_tasks.
    Tasks from invalid plans do not count.
    """

    per_arm = {}
    for arm in ("baseline", "candidate"):
        runs = [r for r in records if r["arm"] == arm]
        valid = [r for r in runs if r["valid"]]
        accepted_tasks = sum(r["task_count"] for r in valid)
        total_cost = sum(r["cost_usd"] for r in runs if r["cost_usd"] is not None)
        per_arm[arm] = {
            "valid_runs": len(valid),
            "runs": len(runs),
            "valid_run_ids": [r["run_id"] for r in valid],
            "accepted_tasks": accepted_tasks,
            "total_estimated_cost_usd": total_cost,
            "cost_per_accepted_task": (
                total_cost / accepted_tasks if accepted_tasks else None
            ),
            "formula": "total_arm_estimated_cost / sum(task_count of VALID runs)",
            "invalid_plans_excluded_from_accepted_tasks": True,
        }
    return per_arm


def classify_run(run: dict) -> str:
    """VALID / INVALID / INCONCLUSIVE from one S8 run record."""

    if run["valid"]:
        return "VALID"
    if run["error_code"]:
        return "INCONCLUSIVE"  # provider error: outcome not established
    if not run["issue_codes"]:
        return "INCONCLUSIVE"  # invalid without a classified reason
    return "INVALID"


def gate_separation(baseline: dict, candidate: dict) -> dict:
    """Report absolute and relative gates separately.

    absolute (adoption): every candidate run must be VALID - enforced regardless
    of the baseline's own failure rate.
    relative (regression): candidate invalid rate vs baseline invalid rate.
    """

    absolute = {
        "candidate_all_valid": candidate["acceptance_rate"] == 1.0,
        "adoption_gate": "any candidate INVALID blocks adoption (conservative)",
    }
    relative = {
        "candidate_invalid_rate": 1.0 - candidate["acceptance_rate"],
        "baseline_invalid_rate": 1.0 - baseline["acceptance_rate"],
        "candidate_not_worse_than_baseline": (
            (1.0 - candidate["acceptance_rate"]) <= (1.0 - baseline["acceptance_rate"])
        ),
        "note": "relative regression is separate from the absolute adoption gate",
    }
    return {"absolute": absolute, "relative": relative}


CATEGORY_EVIDENCE = {
    "dependency_resolution_dag_planning": {
        "genuine_evidence": True,
        "source": [
            "evidence/week6/s8/records.json",
            "evidence/week4/v6/runs/*/plan.json",
        ],
        "runs_available": ">=10 live planner runs",
    },
    "evidence_collection_provenance": {
        "genuine_evidence": False,
        "source": [],
        "note": "no genuine planner-run evidence under this category",
    },
    "validation_acceptance": {
        "genuine_evidence": False,
        "source": [],
        "note": "no genuine planner-run evidence under this category",
    },
    "recovery_invalid_plans": {
        "genuine_evidence": False,
        "source": [],
        "note": "covered by Week 4/5 fault tests, not by live planner runs",
    },
    "multi_step_decomposition": {
        "genuine_evidence": False,
        "source": [],
        "note": "no genuine planner-run evidence under this category",
    },
}


def main() -> int:
    records = json.loads(S8_RECORDS.read_text())
    reconciled = reconcile_cost_per_accepted(records)

    classified = [
        {
            "run_id": r["run_id"],
            "arm": r["arm"],
            "outcome": classify_run(r),
            "valid": r["valid"],
            "cost_usd": r["cost_usd"],
        }
        for r in records
    ]

    baseline_valid = sum(1 for r in records if r["arm"] == "baseline" and r["valid"])
    candidate_valid = sum(1 for r in records if r["arm"] == "candidate" and r["valid"])
    baseline = {"acceptance_rate": baseline_valid / 5}
    candidate = {"acceptance_rate": candidate_valid / 5}

    report = {
        "experiment": "W6-S9",
        "s8_formula_reconciliation": reconciled,
        "run_outcomes": classified,
        "gate_separation": gate_separation(baseline, candidate),
        "category_evidence": CATEGORY_EVIDENCE,
        "generalization": {
            "demonstrated": False,
            "reason": (
                "only one task category (expense planning) has genuine planner-run "
                "evidence; no cross-task generalization can be claimed"
            ),
            "categories_with_evidence": [
                k for k, v in CATEGORY_EVIDENCE.items() if v["genuine_evidence"]
            ],
        },
        "no_new_live_calls": True,
    }

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "integrity.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n"
    )

    print(
        "cost-per-accepted reproduced:",
        reconciled["baseline"]["cost_per_accepted_task"],
        reconciled["candidate"]["cost_per_accepted_task"],
    )
    print(
        "absolute adoption gate blocks:",
        not gate_separation(baseline, candidate)["absolute"]["candidate_all_valid"],
    )
    print(
        "candidate not worse than baseline (relative):",
        gate_separation(baseline, candidate)["relative"][
            "candidate_not_worse_than_baseline"
        ],
    )
    print("generalization demonstrated:", report["generalization"]["demonstrated"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
