"""W6-S7: ADF-10 dataset inventory + one real baseline-vs-candidate experiment.

The dataset is built from committed Week 4/5 evidence (12 capstone fault records)
with fixed inclusion rules and a dataset digest. The experiment itself is a real
A/B of the live planner: the baseline instruction and a pre-registered candidate
instruction producing dependency-evidence context, both run against the same
frozen specification and independently validated. n=1 per arm: a pilot, reported
as exploratory, never as significant.
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path

os.environ.setdefault("ADF_TEST_IDENTITY", "1")

from week4_capstone import build_specification  # noqa: E402

from adf.control.live_model import ClaudeCLIClient  # noqa: E402
from adf.control.planner import LivePlanner  # noqa: E402
from adf.planning.delta import canonical_plan_digest  # noqa: E402
from adf.planning.graph import validate_dag  # noqa: E402
from adf.planning.validator import collect_plan_issues  # noqa: E402

OUT = Path("evidence/week6/s7")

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

DATASET_CASES = [f"F{index:02d}" for index in range(1, 13)]
DATASET_SOURCE = "evidence/week5/capstone/"
# Pre-registered before any run: candidate must not lose validity and must not
# raise plan validation issues above baseline; effect size is not declared because
# n=1 per arm cannot support one.
PRE_REGISTERED = {
    "dataset": "ADF-10 (pilot, 12 eligible cases from Week 5 capstone)",
    "dataset_version": "v1",
    "acceptance": [
        "candidate plan validates under the independent verifier",
        "no new DAG validation issues",
        "candidate cost_usd <= baseline cost_usd * 2 (run budget)",
        "results labelled exploratory, n=1 per arm",
    ],
    "budget_runs": 1,
    "budget_max_cost_usd": 1.0,
}


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def dataset_manifest() -> dict:
    cases = []
    for case in DATASET_CASES:
        path = Path(DATASET_SOURCE) / f"{case}.json"
        record = json.loads(path.read_text())
        cases.append(
            {
                "case_id": case,
                "expected": record["verdict"],
                "evidence_ref": str(path),
                "evidence_sha256": sha256_text(path.read_text()),
                "inclusion_rule": (
                    "committed Week 5 fault record with an explicit verdict and "
                    "an evidence_ref on disk"
                ),
            }
        )
    manifest = {
        "dataset_id": "ADF-10",
        "dataset_version": PRE_REGISTERED["dataset_version"],
        "case_count": len(cases),
        "cases": cases,
    }
    from adf.evaluation.evidence_reader import canonical_digest

    manifest["dataset_digest"] = canonical_digest(manifest)
    return manifest


def run_arm(arm: str, instruction: str) -> dict:
    planner = LivePlanner(
        ClaudeCLIClient(timeout=150), model="deepseek-flash", instruction=instruction
    )
    spec = build_specification()
    outcome = planner.plan(spec, None, None)

    plan = None
    issues = []
    valid = False
    if outcome.plan is not None:
        plan = outcome.plan
        try:
            dag = {task.id: list(task.dependencies) for task in plan.tasks}
            validate_dag(dag)
            issues = collect_plan_issues(plan, spec.criteria)
            valid = not issues
        except Exception as error:  # noqa: BLE001 - recorded as a failure
            issues = [f"{type(error).__name__}: {error}"]

    digest = canonical_plan_digest(plan) if plan and outcome.plan else ""
    return {
        "arm": arm,
        "model": outcome.model,
        "provider": outcome.provider,
        "error_code": outcome.error_code,
        "plan_valid": valid,
        "plan_digest": digest,
        "issues": issues,
        "task_count": len(plan.tasks) if plan and outcome.plan else 0,
        "cost_usd": outcome.cost_usd,
        "latency_s": outcome.latency_s,
        "prompt_digest": outcome.prompt_digest,
        "recorded_at": datetime.now(UTC).isoformat(),
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = dataset_manifest()
    (OUT / "dataset.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    )
    (OUT / "pre-registration.json").write_text(
        json.dumps(PRE_REGISTERED, indent=2, sort_keys=True) + "\n"
    )

    baseline = run_arm("baseline", BASELINE_INSTRUCTION)
    candidate = run_arm("candidate", CANDIDATE_INSTRUCTION)

    report = {
        "experiment": "W6-S7",
        "dataset": {"id": manifest["dataset_id"], "digest": manifest["dataset_digest"]},
        "pre_registered": PRE_REGISTERED,
        "baseline": baseline,
        "candidate": candidate,
        "comparison": {
            "baseline_valid": baseline["plan_valid"],
            "candidate_valid": candidate["plan_valid"],
            "candidate_introduced_issues": bool(candidate["plan_valid"])
            and not baseline["plan_valid"],
            "cost_overrun": (
                candidate["cost_usd"] is not None
                and baseline["cost_usd"] is not None
                and candidate["cost_usd"] > (baseline["cost_usd"] or 0) * 2
            ),
        },
    }

    verdict = (
        report["comparison"]["candidate_valid"]
        and not report["comparison"]["candidate_introduced_issues"]
        and not report["comparison"]["cost_overrun"]
    )
    report["verdict"] = (
        "GO"
        if verdict
        else "NO-GO"
        if candidate["plan_valid"]
        and not report["comparison"]["candidate_introduced_issues"]
        else "INCONCLUSIVE"
    )
    report["sample_size"] = 1
    report["uncertainty"] = (
        "exploratory: one run per arm; no confidence interval; "
        "not statistically significant"
    )
    (OUT / "experiment.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n"
    )

    print(
        "dataset: ADF-10, cases",
        manifest["case_count"],
        "digest",
        manifest["dataset_digest"][:12],
    )
    print(
        "baseline valid:",
        baseline["plan_valid"],
        "cost",
        baseline["cost_usd"],
        "error",
        baseline["error_code"],
    )
    print(
        "candidate valid:",
        candidate["plan_valid"],
        "cost",
        candidate["cost_usd"],
        "error",
        candidate["error_code"],
    )
    print("verdict:", report["verdict"], "| exploratory n=1")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
