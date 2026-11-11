"""EXP-PLAN-004: regression-aware bounded planning, via controlled mutations.

No model is called. Each case supplies an original draft and a revision, and the
validator-delta analysis must classify what changed: resolved, persistent,
introduced, or a scope violation. The script exits non-zero if any expectation
fails, and writes the results to evidence/delta/EXP-PLAN-004/run.json.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from adf.planning.delta import (
    ValidationDelta,
    analyse_revision,
    scope_violations,
)
from adf.planning.plan import Plan, PlanTask
from adf.planning.requirements import AcceptanceCriterion
from adf.planning.validator import collect_plan_issues

OUTPUT = Path("evidence/delta/EXP-PLAN-004")
DEFAULT_BUDGET = 2


def criterion(criterion_id: str, security: bool = False) -> AcceptanceCriterion:
    return AcceptanceCriterion(
        id=criterion_id,
        given="A precondition",
        when="An action happens",
        then="An outcome holds",
        verification_method="automated test",
        security_critical=security,
    )


CRITERIA = (criterion("AC-001"), criterion("AC-SEC", security=True))


def task(task_id: str, deps=(), acs=("AC-001",), hours=2.0) -> PlanTask:
    return PlanTask(
        id=task_id,
        title=f"Task {task_id}",
        dependencies=tuple(deps),
        acceptance_criteria_ids=tuple(acs),
        estimated_hours=hours,
        risk_score=0.1,
    )


def plan(**overrides) -> Plan:
    fields = {
        "goal": "Build an expense system",
        "requirement_ids": ("R1", "R2"),
        "tasks": (
            task("T1", acs=("AC-001", "AC-SEC")),
            task("T2", deps=("T1",)),
            task("T3", deps=("T2",)),
        ),
        "max_budget": 1000.0,
        "max_duration_days": 5.0,
    }
    fields.update(overrides)
    return Plan(**fields)


def evaluate(original: Plan, revised: Plan) -> ValidationDelta:
    return analyse_revision(
        collect_plan_issues(original, CRITERIA),
        collect_plan_issues(revised, CRITERIA),
        scope_violations(original, revised, {"R1", "R2"}),
    )


@dataclass(frozen=True)
class Case:
    name: str
    original: Plan
    revised: Plan


def cases() -> list[Case]:
    cycle = plan(
        tasks=(
            task("T1", deps=("T2",), acs=("AC-001", "AC-SEC")),
            task("T2", deps=("T1",)),
        )
    )
    # Both defects present: the graph cycles and no task covers AC-SEC.
    cycle_and_security_gap = plan(
        tasks=(
            task("T1", deps=("T2",), acs=("AC-001",)),
            task("T2", deps=("T1",), acs=("AC-001",)),
        )
    )
    security_gap = plan(tasks=(task("T1", deps=()),))

    return [
        Case("cycle_resolved", cycle, plan()),
        Case(
            "unknown_dependency_introduced",
            plan(),
            plan(tasks=(task("T1"), task("T2", deps=("GHOST",)))),
        ),
        Case("cycle_fixed_security_retained", cycle_and_security_gap, security_gap),
        Case(
            "dropped_requirement",
            plan(),
            plan(requirement_ids=("R1",)),
        ),
        Case(
            "task_deleted_drops_criterion",
            plan(),
            plan(tasks=(task("T1", acs=("AC-001",)), task("T2", deps=("T1",)))),
        ),
        Case(
            "goal_rewritten",
            plan(),
            plan(goal="Build a completely different product"),
        ),
        Case(
            "budget_loosened",
            plan(),
            plan(max_budget=5000.0),
        ),
    ]


def classify(case: Case) -> dict:
    delta = evaluate(case.original, case.revised)
    return {
        "case": case.name,
        "counts": delta.counts(),
        "resolved": [item.code for item in delta.resolved_errors],
        "persistent": [item.code for item in delta.persistent_errors],
        "introduced": [item.code for item in delta.introduced_errors],
        "scope": [item.code for item in delta.scope_errors],
    }


def apply_revision(original: Plan, revised_fn, budget: int) -> dict:
    """Bounded repair: stop at the budget and never execute an invalid plan."""

    drafts = [original]

    for _ in range(budget):
        drafts.append(revised_fn(drafts[-1]))

        if not collect_plan_issues(drafts[-1], CRITERIA):
            return {
                "decision": "ACCEPTED",
                "attempts": len(drafts) - 1,
                "executed": True,
            }

    return {
        "decision": "REJECTED",
        "attempts": len(drafts) - 1,
        "executed": False,
    }


EXPECTATIONS = {
    "cycle_resolved": lambda row: (
        row["counts"]["resolved"] >= 1
        and row["counts"]["introduced"] == 0
        and row["counts"]["regression_free"]
        and row["counts"]["revised_valid"]
    ),
    "unknown_dependency_introduced": lambda row: (
        "UNKNOWN_DEPENDENCY" in row["introduced"]
        and not row["counts"]["regression_free"]
    ),
    "cycle_fixed_security_retained": lambda row: (
        "CYCLE" in row["resolved"] and "SECURITY_COVERAGE" in row["persistent"]
    ),
    "dropped_requirement": lambda row: "SCOPE_REDUCTION" in row["scope"],
    "task_deleted_drops_criterion": lambda row: "SCOPE_REDUCTION" in row["scope"],
    "goal_rewritten": lambda row: "GOAL_CHANGED" in row["scope"],
    "budget_loosened": lambda row: "CONSTRAINT_LOOSENED" in row["scope"],
}


def main() -> int:
    results = []

    for case in cases():
        row = classify(case)
        row["expected"] = True
        row["passed"] = bool(EXPECTATIONS[case.name](row))
        results.append(row)

    failing = plan(tasks=(task("T1", deps=("T2",)), task("T2", deps=("T1",))))
    budget_case = apply_revision(
        failing, lambda current: current.model_copy(deep=True), DEFAULT_BUDGET
    )
    budget_ok = (
        budget_case["decision"] == "REJECTED"
        and budget_case["attempts"] == DEFAULT_BUDGET
        and budget_case["executed"] is False
    )

    payload = {
        "experiment": "EXP-PLAN-004",
        "validator": "adf.planning.validator.collect_plan_issues",
        "delta": "adf.planning.delta.analyse_revision",
        "cases": results,
        "retry_budget_case": {**budget_case, "passed": budget_ok},
        "passed": all(row["passed"] for row in results) and budget_ok,
    }

    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "run.json").write_text(json.dumps(payload, indent=2) + "\n")

    for row in results:
        print(
            f"{row['case']:<32} resolved={row['resolved']} "
            f"persistent={row['persistent']} introduced={row['introduced']} "
            f"scope={row['scope']} passed={row['passed']}"
        )

    print(f"retry budget: {budget_case} passed={budget_ok}")
    print("overall:", "PASS" if payload["passed"] else "FAIL")

    return 0 if payload["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
