"""W6-S11: genuine cross-category evidence acquisition.

Four genuinely distinct task specifications (one per uncovered category), each
with its own goal, requirements, acceptance criteria and frozen input. Each runs
the live planner twice; every output is independently validated and registered with
provenance. Acquisition is the deliverable - this script makes no claim that the
evidence demonstrates generalization, only that it exists and is registered.
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path

os.environ.setdefault("ADF_TEST_IDENTITY", "1")

from adf.control.live_model import ClaudeCLIClient  # noqa: E402
from adf.control.planner import LivePlanner  # noqa: E402
from adf.evaluation.evidence_registry import (  # noqa: E402
    EvidenceClass,
    EvidenceRecord,
    EvidenceRegistry,
)
from adf.planning.delta import canonical_plan_digest  # noqa: E402
from adf.planning.goal import Goal  # noqa: E402
from adf.planning.graph import validate_dag  # noqa: E402
from adf.planning.requirements import AcceptanceCriterion, Requirement  # noqa: E402
from adf.planning.specification import FrozenSpecification  # noqa: E402
from adf.planning.validator import collect_plan_issues  # noqa: E402

OUT = Path("evidence/week6/s11")
MODEL = os.environ.get("ADF_PLANNER_MODEL", "deepseek-flash")
RUNS_PER_CATEGORY = 2

CATEGORIES = {
    "evidence_collection_provenance": (
        Goal(
            statement="Collect every execution result as signed, digest-bound evidence with provenance.",  # noqa: E501
            success_measures=(
                "evidence captured",
                "evidence digestible",
                "provenance verified",
            ),
        ),
        (
            Requirement(
                id="REQ-CAPTURE",
                description="Capture per-step execution evidence with an id and source.",  # noqa: E501
                priority="high",
                acceptance_criteria=(
                    AcceptanceCriterion(
                        id="AC-CAP-1",
                        given="a completed task",
                        when="its result is recorded",
                        then="an evidence record with id, source and status exists",
                        verification_method="test.run",
                    ),
                ),
            ),
            Requirement(
                id="REQ-DIGEST",
                description="Bind every evidence record to a digest so modification is detectable.",  # noqa: E501
                priority="high",
                acceptance_criteria=(
                    AcceptanceCriterion(
                        id="AC-DIG-1",
                        given="an evidence record",
                        when="its bytes change",
                        then="an integrity check fails",
                        verification_method="test.run",
                    ),
                ),
            ),
        ),
        (
            "Produce a plan that captures, digests and verifies execution evidence "
            "with provenance. Satisfy every requirement and criterion."
        ),
    ),
    "validation_acceptance": (
        Goal(
            statement="Validate that every deliverable satisfies deterministic acceptance criteria, including negatives.",  # noqa: E501
            success_measures=(
                "criteria mapped",
                "negative tests present",
                "security critical enforced",
            ),
        ),
        (
            Requirement(
                id="REQ-MAP",
                description="Map every acceptance criterion to a concrete executable check.",  # noqa: E501
                priority="high",
                acceptance_criteria=(
                    AcceptanceCriterion(
                        id="AC-MAP-1",
                        given="an acceptance criterion",
                        when="the plan is reviewed",
                        then="a task references and checks that criterion",
                        verification_method="test.run",
                    ),
                ),
            ),
            Requirement(
                id="REQ-NEG",
                description="Cover each criterion with at least one negative test.",
                priority="high",
                acceptance_criteria=(
                    AcceptanceCriterion(
                        id="AC-NEG-1",
                        given="a requirement",
                        when="tests are authored",
                        then="a negative case rejects an invalid input",
                        verification_method="test.run",
                    ),
                ),
            ),
        ),
        (
            "Produce a plan that maps every acceptance criterion to a task and "
            "includes negative tests. Satisfy every requirement and criterion."
        ),
    ),
    "recovery": (
        Goal(
            statement="Recover from unknown external outcomes without blind retries or invented success.",  # noqa: E501
            success_measures=(
                "unknown detected",
                "reconciliation scheduled",
                "no duplicate effect",
            ),
        ),
        (
            Requirement(
                id="REQ-DETECT",
                description="Detect when an external effect has an unknown outcome.",
                priority="high",
                acceptance_criteria=(
                    AcceptanceCriterion(
                        id="AC-DET-1",
                        given="a provider response is lost",
                        when="recovery runs",
                        then="the effect is marked unknown, not succeeded",
                        verification_method="test.run",
                    ),
                ),
            ),
            Requirement(
                id="REQ-NOBLIND",
                description="Never resubmit an unknown-effect request without reconciliation evidence.",  # noqa: E501
                priority="security-critical",
                acceptance_criteria=(
                    AcceptanceCriterion(
                        id="AC-NOBLIND-1",
                        given="an unknown effect",
                        when="recovery is attempted",
                        then="no blind resubmission occurs",
                        verification_method="test.run",
                    ),
                ),
            ),
        ),
        (
            "Produce a plan that detects unknown outer outcomes, schedules "
            "reconciliation and never blind-resubmits. Satisfy every requirement and criterion."  # noqa: E501
        ),
    ),
    "multi_step_decomposition": (
        Goal(
            statement="Decompose a 12-step shipment workflow into ordered, budgeted, dependent tasks.",  # noqa: E501
            success_measures=(
                "ordered decomposition",
                "dependencies explicit",
                "within budget",
            ),
        ),
        (
            Requirement(
                id="REQ-ORD",
                description="The plan orders all twelve steps with explicit dependencies.",  # noqa: E501
                priority="high",
                acceptance_criteria=(
                    AcceptanceCriterion(
                        id="AC-ORD-1",
                        given="a twelve-step shipment workflow",
                        when="it is decomposed",
                        then="every step is a task with declared dependencies",
                        verification_method="test.run",
                    ),
                ),
            ),
            Requirement(
                id="REQ-BUDGET",
                description="The decomposed plan fits the declared time and cost budget.",  # noqa: E501
                priority="high",
                acceptance_criteria=(
                    AcceptanceCriterion(
                        id="AC-BUD-1",
                        given="the plan",
                        when="its effort is summed",
                        then="it does not exceed the budget",
                        verification_method="test.live",
                    ),
                ),
            ),
        ),
        (
            "Produce a plan that decomposes the twelve shipment steps into ordered "
            "dependent tasks within budget. Satisfy every requirement and criterion."
        ),
    ),
}


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_specs() -> dict[str, FrozenSpecification]:
    specs = {}
    for category, (goal, requirements, _) in CATEGORIES.items():
        specs[category] = FrozenSpecification(
            goal=goal,
            requirements=requirements,
            criteria=tuple(
                criterion
                for requirement in requirements
                for criterion in requirement.acceptance_criteria
            ),
            max_budget=8.0,
            max_duration_days=3.0,
        )
    return specs


def run_once(
    category: str, spec: FrozenSpecification, instruction: str, index: int
) -> dict:
    run_id = f"S11-{category}-{index:02d}-{datetime.now(UTC).strftime('%H%M%S')}"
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
        except Exception as error:  # noqa: BLE001 - recorded as a failure
            issues = [f"{type(error).__name__}: {error}"]

    return {
        "run_id": run_id,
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
        "error_code": outcome.error_code,
        "spec_digest": spec.digest,
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    Path("evidence/week6/s11/registry.db").unlink(
        missing_ok=True
    )  # reproducible rebuild
    specs = build_specs()
    records: list[dict] = []
    inclusion = {
        category: {
            "spec_digest": spec.digest,
            "goal": spec.goal.statement,
            "requirement_ids": sorted(spec.requirement_ids),
            "categories_kept_distinct": True,
            "inclusion_criteria": (
                "genuinely distinct specification; independent verification; "
                "pre-registered before execution; never combined with another category"
            ),
        }
        for category, spec in specs.items()
    }

    for category, spec in specs.items():
        for index in range(1, RUNS_PER_CATEGORY + 1):
            records.append(run_once(category, spec, CATEGORIES[category][2], index))

    (OUT / "records.json").write_text(
        json.dumps(records, indent=2, sort_keys=True) + "\n"
    )

    registry = EvidenceRegistry(OUT / "registry.db")
    rows = []
    for descriptor in records:
        record = EvidenceRecord(
            record_id=descriptor["run_id"],
            evidence_class=EvidenceClass.LIVE_EXPERIMENTAL,
            task_id=f"{descriptor['category']}-{descriptor['run_index']}",
            category=descriptor["category"],
            spec_id=descriptor["spec_digest"][:12],
            planner_raw=f"{MODEL}:s11",
            experiment_id="week6_s11",
            arm="single",
            harness_version="week6_s11",
            outcome=descriptor["outcome"],
            cost_usd=descriptor["cost_usd"],
            failures=descriptor["issue_codes"],
            interventions=0,
            source_path="evidence/week6/s11/records.json",
            source_sha256=sha256_text((OUT / "records.json").read_text()),
        )
        rows.append(record)
        registry.add(record)

    summary = {
        "experiment": "W6-S11",
        "inclusion_criteria": inclusion,
        "per_category": {
            category: {
                "runs": sum(1 for r in records if r["category"] == category),
                "valid": sum(
                    1 for r in records if r["category"] == category and r["valid"]
                ),
            }
            for category in specs
        },
        "registry_coverage": registry.coverage(),
        "generalization": {
            "claimed": False,
            "reason": (
                "acquisition complete; eligibility gate reached but this is not a "
                "demonstration - until distinct specs, independent repeated evidence "
                "and pre-registered acceptance pass review, generalization is not claimed"  # noqa: E501
            ),
        },
    }
    (OUT / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n"
    )
    (OUT / "coverage-update.json").write_text(
        json.dumps(registry.coverage(), indent=2, sort_keys=True) + "\n"
    )

    for category, spec in specs.items():
        valid = sum(1 for r in records if r["category"] == category and r["valid"])
        print(
            f"{category:<38} runs={RUNS_PER_CATEGORY} valid={valid} spec={spec.digest[:12]}"  # noqa: E501
        )
    print(
        "registry categories:",
        registry.coverage()["categories_with_live_or_historical_evidence"],
    )
    print("generalization claimed:", summary["generalization"]["claimed"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
