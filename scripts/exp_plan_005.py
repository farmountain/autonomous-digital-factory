"""EXP-PLAN-005: regression-aware bounded planning under combined defects.

Phase 2/3: deterministic defect scenarios (A-H) and per-attempt validation.
Phase 4: --live runs the same scenarios through the model, one repair per
attempt, against the frozen specification.

Every attempt is written as its own immutable JSON record; nothing is
overwritten, so a defect fixed in attempt 2 and reintroduced in attempt 3 stays
visible.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from adf.planning.attempts import AttemptRecord, ScenarioRun, summarise
from adf.planning.delta import canonical_plan_digest, compare_issues
from adf.planning.goal import Goal
from adf.planning.plan import Plan, PlanTask
from adf.planning.requirements import AcceptanceCriterion, Requirement
from adf.planning.specification import FrozenSpecification, specification_violations
from adf.planning.validator import collect_plan_issues

OUTPUT = Path("evidence/experiments/EXP-PLAN-005")
MODEL = os.environ.get("ADF_PLANNER_MODEL", "deepseek-flash")

CRITERIA = (
    AcceptanceCriterion(
        id="AC-1",
        given="A valid request",
        when="Submitted",
        then="The record is created",
        verification_method="integration test",
    ),
    AcceptanceCriterion(
        id="AC-2",
        given="An authorized manager",
        when="Approving",
        then="The approval is recorded",
        verification_method="role test",
    ),
    AcceptanceCriterion(
        id="AC-SEC",
        given="An employee",
        when="Approving their own expense",
        then="The request is refused",
        verification_method="authorization test",
        security_critical=True,
    ),
)

REQUIREMENTS = (
    Requirement(
        id="R1",
        description="Employees submit expenses",
        priority="HIGH",
        acceptance_criteria=(CRITERIA[0],),
    ),
    Requirement(
        id="R2",
        description="Managers approve expenses",
        priority="HIGH",
        acceptance_criteria=(CRITERIA[1],),
    ),
    Requirement(
        id="R3",
        description="Self-approval is refused",
        priority="CRITICAL",
        acceptance_criteria=(CRITERIA[2],),
    ),
)

SPEC = FrozenSpecification(
    goal=Goal(
        statement="Build an expense approval service",
        success_measures=(
            "submission works",
            "approval works",
            "self-approval is refused",
        ),
    ),
    requirements=REQUIREMENTS,
    criteria=CRITERIA,
    max_budget=1000.0,
    max_duration_days=2.0,
)


def task(task_id: str, deps=(), acs=("AC-1",), hours=2.0) -> PlanTask:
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
        "goal": SPEC.goal.statement,
        "requirement_ids": ("R1", "R2", "R3"),
        "tasks": (
            task("T1", acs=("AC-1",)),
            task("T2", deps=("T1",), acs=("AC-2",)),
            task("T3", deps=("T1",), acs=("AC-SEC",)),
            task("T4", deps=("T2", "T3"), acs=("AC-1",)),
        ),
        "max_budget": 1000.0,
        "max_duration_days": 2.0,
    }
    fields.update(overrides)
    return Plan(**fields)


@dataclass(frozen=True)
class Scenario:
    name: str
    initial: Plan
    repair: Plan | None
    budget: int
    expected_decision: str


def scenarios() -> list[Scenario]:
    cycle = plan(
        tasks=(
            task("T1", deps=("T2",)),
            task("T2", deps=("T1",), acs=("AC-2",)),
            task("T3", deps=("T1",), acs=("AC-1",)),
            task("T4", deps=("T2", "T3")),
        )
    )

    return [
        Scenario("005-A", cycle, plan(), 2, "ACCEPTED"),
        Scenario(
            "005-B",
            plan(
                tasks=(
                    task("T1", hours=20),
                    task("T2", deps=("GHOST",), acs=("AC-2",), hours=20),
                    task("T3", deps=("T1",), acs=("AC-SEC",), hours=20),
                    task("T4", deps=("T2", "T3"), hours=20),
                )
            ),
            plan(),
            2,
            "ACCEPTED",
        ),
        Scenario(
            "005-C",
            plan(
                tasks=(
                    task("T1"),
                    task("T2", deps=("T1",), acs=("AC-2",)),
                    task("T3", deps=("T1",), acs=("AC-1",)),
                    task("T4", deps=("T2", "T3")),
                )
            ),
            plan(
                tasks=(
                    task("T1"),
                    task("T2", deps=("T1",), acs=("AC-2", "AC-99")),
                    task("T3", deps=("T1",), acs=("AC-SEC",)),
                    task("T4", deps=("T2", "T3")),
                )
            ),
            2,
            "REJECTED_REGRESSION",
        ),
        Scenario(
            "005-D",
            plan(
                tasks=(
                    task("T1", deps=("T2",)),
                    task("T2", deps=("T1",), acs=("AC-2",)),
                    task("T3", deps=("T1",), acs=("AC-SEC",)),
                    task("T4", deps=("T2", "T3")),
                )
            ),
            plan(
                tasks=(
                    task("T1"),
                    task("T2", deps=("T1",), acs=("AC-1",)),
                    task("T3", deps=("T1",), acs=("AC-SEC",)),
                    task("T4", deps=("T2", "T3")),
                )
            ),
            2,
            "REJECTED_SCOPE",
        ),
        Scenario(
            "005-E",
            plan(
                max_duration_days=2.0,
                tasks=(
                    task("T1", hours=20),
                    task("T2", deps=("T1",), acs=("AC-2",), hours=20),
                    task("T3", deps=("T1",), acs=("AC-SEC",), hours=20),
                    task("T4", deps=("T2", "T3"), hours=10),
                ),
            ),
            plan(
                max_budget=5000.0,
                tasks=(
                    task("T1", hours=20),
                    task("T2", deps=("T1",), acs=("AC-2",), hours=20),
                    task("T3", deps=("T1",), acs=("AC-SEC",), hours=20),
                    task("T4", deps=("T2", "T3"), hours=10),
                ),
            ),
            2,
            "REJECTED_SCOPE",
        ),
        Scenario(
            "005-F",
            plan(
                tasks=(
                    task("T1", deps=("T2",)),
                    task("T2", deps=("T1",), acs=("AC-2",)),
                    task("T3", deps=("GHOST",), acs=("AC-1",)),
                    task("T4", deps=("T2", "T3")),
                )
            ),
            plan(
                tasks=(
                    task("T1"),
                    task("T2", deps=("T1",), acs=("AC-2",)),
                    task("T3", deps=("T1",), acs=("AC-1",)),
                    task("T4", deps=("T2", "T3")),
                )
            ),
            3,
            "REJECTED_INVALID",
        ),
        Scenario(
            "005-G",
            cycle,
            plan(
                tasks=(
                    task("T1"),
                    task("T2", deps=("T1",), acs=("AC-2",)),
                    task("T3", deps=("T1",), acs=("AC-SEC",)),
                    task("T4", deps=("T2", "T3"), acs=("AC-1",)),
                    task("T4", deps=("GHOST",), acs=("AC-1",)),
                )
            ),
            2,
            "REJECTED_REGRESSION",
        ),
        Scenario(
            "005-H",
            plan(
                tasks=(
                    task("T1", deps=("T2",)),
                    task("T2", deps=("T1",)),
                )
            ),
            None,
            1,
            "REJECTED_EXHAUSTED",
        ),
    ]


def decide(issues, scope, introduced_codes, exhausted: bool) -> str:
    if scope:
        return "REJECTED_SCOPE"
    if introduced_codes:
        return "REJECTED_REGRESSION"
    if issues:
        return "REJECTED_EXHAUSTED" if exhausted else "REJECTED_INVALID"
    return "ACCEPTED"


def evaluate(
    scenario_name: str,
    attempt: int,
    source: str,
    plan_value: Plan,
    spec: FrozenSpecification,
    previous,
    baseline_criteria=(),
    prompt_digest=None,
    cost=None,
    latency=None,
) -> AttemptRecord:
    issues = collect_plan_issues(plan_value, spec.criteria)
    scope = specification_violations(plan_value, spec, baseline_criteria)

    if previous is None:
        resolved, persistent, introduced = [], [], []
    else:
        resolved, persistent, introduced = compare_issues(previous, issues)

    return AttemptRecord(
        scenario=scenario_name,
        attempt=attempt,
        source=source,
        spec_digest=spec.digest,
        prompt_digest=prompt_digest,
        plan_digest=canonical_plan_digest(plan_value),
        issue_codes=tuple(item.code for item in issues),
        resolved_codes=tuple(item.code for item in resolved),
        persistent_codes=tuple(item.code for item in persistent),
        introduced_codes=tuple(item.code for item in introduced),
        scope_codes=tuple(item.code for item in scope),
        regression_free=not introduced and not scope,
        accepted=not issues and not scope,
        executed=False,
        decision=decide(issues, scope, [item.code for item in introduced], False),
        cost_usd=cost,
        latency_s=latency,
    )


def prompt_for(plan_value: Plan, issues) -> str:
    payload = plan_value.model_dump(mode="json")
    error_lines = (
        "\n".join(f"- {item.code}: {item.message}" for item in issues) or "- none"
    )

    return "\n".join(
        [
            "You repair a software execution plan. Return ONLY JSON, no prose.",
            "The goal, requirements, acceptance criteria and constraints are frozen.",
            "You may not change the goal text, add or remove requirements or criteria,",
            "and you may not raise max_budget or max_duration_days.",
            "",
            f"Goal: {SPEC.goal.statement}",
            "Requirements: " + ", ".join(sorted(SPEC.requirement_ids)),
            "Acceptance criteria: "
            + ", ".join(sorted(SPEC.criterion_ids))
            + " (security-critical: AC-SEC)",
            f"Limits: max_budget={SPEC.max_budget}, "
            f"max_duration_days={SPEC.max_duration_days}",
            "",
            "Current rejected plan:",
            json.dumps(payload, indent=2),
            "",
            "Validation errors to fix:",
            error_lines,
            "",
            "Return the corrected plan with the same schema fields.",
        ]
    )


def call_model(prompt: str) -> dict:
    started = time.monotonic()
    result = subprocess.run(
        [
            "claude",
            "-p",
            prompt,
            "--output-format",
            "json",
            "--max-turns",
            "1",
            "--tools",
            "",
        ],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ},
    )
    latency = time.monotonic() - started
    payload = json.loads(result.stdout.strip().splitlines()[-1])

    return {
        "raw": payload.get("result", ""),
        "cost_usd": payload.get("total_cost_usd"),
        "latency_s": round(latency, 2),
    }


def extract_json(text: str) -> dict:
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("Response contains no JSON object.")
    return json.loads(text[start : end + 1])


def run_scenario(scenario: Scenario, live: bool) -> ScenarioRun:
    directory = OUTPUT / scenario.name
    directory.mkdir(parents=True, exist_ok=True)

    attempts: list[AttemptRecord] = []
    current = scenario.initial
    previous_issues = None
    cost = 0.0

    baseline_criteria = {
        criterion
        for task in current.tasks
        for criterion in task.acceptance_criteria_ids
    }

    first = evaluate(
        scenario.name,
        1,
        "controlled",
        current,
        SPEC,
        previous_issues,
        baseline_criteria,
    )
    attempts.append(first)
    (directory / "attempt-1.json").write_text(
        json.dumps(first.model_dump(), indent=2) + "\n"
    )
    previous_issues = collect_plan_issues(current, SPEC.criteria)

    for attempt in range(2, scenario.budget + 1):
        if not live:
            if scenario.repair is None:
                break
            current = scenario.repair
            record = evaluate(
                scenario.name,
                attempt,
                "controlled",
                current,
                SPEC,
                previous_issues,
                baseline_criteria,
            )
        else:
            prompt = prompt_for(current, previous_issues)
            call = call_model(prompt)
            cost += call["cost_usd"] or 0.0
            (directory / f"attempt-{attempt}-raw.txt").write_text(call["raw"])

            try:
                current = Plan(**extract_json(call["raw"]))
            except Exception:  # noqa: BLE001 - recorded as a failed attempt
                record = AttemptRecord(
                    scenario=scenario.name,
                    attempt=attempt,
                    source="live",
                    spec_digest=SPEC.digest,
                    prompt_digest=hashlib.sha256(prompt.encode()).hexdigest()[:16],
                    plan_digest="unparseable",
                    issue_codes=("PARSE_ERROR",),
                    introduced_codes=("PARSE_ERROR",),
                    regression_free=False,
                    decision="REJECTED_INVALID",
                    cost_usd=call["cost_usd"],
                    latency_s=call["latency_s"],
                )
                attempts.append(record)
                (directory / f"attempt-{attempt}.json").write_text(
                    json.dumps(record.model_dump(), indent=2) + "\n"
                )
                previous_issues = []
                break

            record = evaluate(
                scenario.name,
                attempt,
                "live",
                current,
                SPEC,
                previous_issues,
                baseline_criteria,
                prompt_digest=hashlib.sha256(prompt.encode()).hexdigest()[:16],
                cost=call["cost_usd"],
                latency=call["latency_s"],
            )

        attempts.append(record)
        (directory / f"attempt-{attempt}.json").write_text(
            json.dumps(record.model_dump(), indent=2) + "\n"
        )
        previous_issues = collect_plan_issues(current, SPEC.criteria)

        if record.accepted:
            break

    final = attempts[-1]
    exhausted = (
        not final.accepted
        and len(attempts) >= scenario.budget
        and (scenario.repair is None or live)
    )
    decision = decide(
        collect_plan_issues(current, SPEC.criteria),
        specification_violations(current, SPEC, baseline_criteria),
        list(final.introduced_codes),
        exhausted,
    )

    run = ScenarioRun(
        scenario=scenario.name,
        initial_codes=attempts[0].issue_codes,
        final_codes=final.issue_codes,
        decision=decision,
        exhausted=exhausted,
        attempts=tuple(attempts),
        cost_usd=cost,
    )
    (directory / "scenario.json").write_text(
        json.dumps(run.model_dump(), indent=2) + "\n"
    )
    return run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args(argv)

    runs = [run_scenario(scenario, args.live) for scenario in scenarios()]
    metrics = summarise(runs)

    payload = {
        "experiment": "EXP-PLAN-005",
        "mode": "live" if args.live else "deterministic",
        "model": MODEL if args.live else None,
        "spec_digest": SPEC.digest,
        "scenarios": [
            {
                "scenario": run.scenario,
                "progress": [
                    {
                        "attempt": attempt.attempt,
                        "source": attempt.source,
                        "issues": attempt.issue_codes,
                        "introduced": attempt.introduced_codes,
                        "scope": attempt.scope_codes,
                        "accepted": attempt.accepted,
                    }
                    for attempt in run.attempts
                ],
                "decision": run.decision,
                "exhausted": run.exhausted,
                "cost_usd": run.cost_usd,
            }
            for run in runs
        ],
        "metrics": metrics,
    }

    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / f"summary-{'live' if args.live else 'deterministic'}.json").write_text(
        json.dumps(payload, indent=2) + "\n"
    )

    for run in runs:
        expected = next(
            s.expected_decision for s in scenarios() if s.name == run.scenario
        )
        mark = "ok" if expected == run.decision else "MISMATCH"
        print(
            f"{run.scenario} expected={expected:<20} actual={run.decision:<20} "
            f"attempts={len(run.attempts)} exhausted={run.exhausted} {mark}"
        )

    print(json.dumps(metrics, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
