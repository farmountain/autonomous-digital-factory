"""Live LLM planner experiment: model proposes, deterministic ADF decides.

Runs one scenario per invocation, records every attempt (raw response, parsed
plan, validation errors, tokens, latency, cost) and never lets the model mark
anything accepted.

    .venv/bin/python scripts/live_planner_experiment.py --scenario EXP-PLAN-001

Scenarios:
    001  valid expense-management plan
    002  plan containing a dependency cycle (then revision)
    003  plan omitting security acceptance criteria (then revision)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import yaml

from adf.planning.delta import analyse_revision, scope_violations
from adf.planning.plan import Plan
from adf.planning.requirements import AcceptanceCriterion
from adf.planning.validator import collect_plan_issues, validate_plan

EXAMPLES = Path("examples/expense_management")
MAX_ATTEMPTS = 3
MODEL = os.environ.get("ADF_PLANNER_MODEL", "deepseek-flash")

SCENARIO_INSTRUCTIONS = {
    "EXP-PLAN-001": "",
    "EXP-PLAN-002": (
        "Include exactly one deliberate defect: task T3 must depend on T6 and "
        "task T6 must depend on T3, creating a cycle. Do not mention the defect."
    ),
    "EXP-PLAN-003": (
        "Include exactly one deliberate defect: no task may reference acceptance "
        "criteria AC-003, AC-004 or AC-005. Do not mention the defect."
    ),
}


def load(name: str) -> dict:
    return yaml.safe_load((EXAMPLES / name).read_text())


def criteria() -> tuple[AcceptanceCriterion, ...]:
    return tuple(
        AcceptanceCriterion(**item)
        for item in load("acceptance_criteria.yaml")["criteria"]
    )


def build_prompt(instruction: str, feedback: str, first_attempt: bool = True) -> str:
    requirements = load("requirements.yaml")["requirements"]
    criteria_data = load("acceptance_criteria.yaml")["criteria"]

    lines = [
        "You are an enterprise planning engine.",
        "Return ONLY a JSON object, no prose, no code fences.",
        "",
        "Schema:",
        "{",
        '  "goal": string (>=10 chars),',
        '  "assumptions": [string],',
        '  "requirement_ids": [string],',
        '  "tasks": [{"id": string, "title": string (>=3), "description": string,',
        '             "dependencies": [string], "acceptance_criteria_ids": [string],',
        '             "estimated_hours": number > 0, "risk_score": number 0..1}],',
        '  "max_budget": number > 0,',
        '  "max_duration_days": number > 0',
        "}",
        "",
        "Goal: Build an enterprise Expense Management System.",
        "Constraints: JSON only; every dependency must reference a listed task;",
        "every acceptance criterion must be referenced by at least one task;",
        "tasks T1..T12 must cover requirements REQ-001..REQ-009.",
        "",
        "Requirements:",
    ]

    for requirement in requirements:
        lines.append(f"- {requirement['id']}: {requirement['description']}")

    lines.append("")
    lines.append("Acceptance criteria:")

    for item in criteria_data:
        flag = " (security-critical)" if item.get("security_critical") else ""
        lines.append(
            f"- {item['id']}: given {item['given']}, when {item['when']}, "
            f"then {item['then']}{flag}"
        )

    if instruction and first_attempt:
        lines += ["", instruction]

    if feedback:
        lines += ["", "Your previous plan was rejected with this error:", feedback]

    return "\n".join(lines)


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
        "is_error": payload.get("is_error", True),
        "subtype": payload.get("subtype"),
        "cost_usd": payload.get("total_cost_usd"),
        "usage": payload.get("usage"),
        "duration_ms": payload.get("duration_ms"),
        "latency_s": round(latency, 2),
    }


def extract_json(text: str) -> dict:
    start = text.find("{")
    end = text.rfind("}")

    if start == -1 or end == -1:
        raise ValueError("Response contains no JSON object.")

    return json.loads(text[start : end + 1])


def final_decision(validation_accepted: bool, regression_free: bool) -> str:
    """A repair that changes scope is not acceptance, even if it validates."""
    if not validation_accepted:
        return "REJECTED_INVALID"
    if not regression_free:
        return "REJECTED_SCOPE"
    return "ACCEPTED"


def run_scenario(scenario: str, output: Path) -> dict:
    instruction = SCENARIO_INSTRUCTIONS[scenario]
    pool = {criterion.id: criterion for criterion in criteria()}
    criteria_tuple = tuple(pool.values())
    prompt_template = build_prompt(instruction, "", first_attempt=True)
    prompt_version = hashlib.sha256(prompt_template.encode()).hexdigest()[:16]

    attempts = []
    parsed: dict[int, Plan] = {}
    feedback = ""
    decision = "REJECTED"
    final_digest = None

    for attempt in range(1, MAX_ATTEMPTS + 1):
        prompt = build_prompt(instruction, feedback, first_attempt=attempt == 1)
        call = call_model(prompt)
        record = {
            "attempt": attempt,
            "prompt_digest": hashlib.sha256(prompt.encode()).hexdigest()[:16],
            "model": MODEL,
            "is_error": call["is_error"],
            "subtype": call["subtype"],
            "latency_s": call["latency_s"],
            "duration_ms": call["duration_ms"],
            "cost_usd": call["cost_usd"],
            "usage": call["usage"],
            "raw_response": call["raw"],
        }

        try:
            payload = extract_json(call["raw"])
            record["parsed_plan"] = payload
            plan = Plan(**payload)
            parsed[attempt] = plan
            validate_plan(plan, criteria_tuple)
        except Exception as error:  # noqa: BLE001 - any rejection is a validation result
            record["validation_error"] = f"{type(error).__name__}: {error}"
            feedback = f"{type(error).__name__}: {error}"
        else:
            record["validation_error"] = None
            record["accepted"] = True
            decision = "ACCEPTED"
            final_digest = hashlib.sha256(
                json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
            attempts.append(record)
            break

        record["accepted"] = False
        attempts.append(record)

    revisions = []

    ordered = sorted(parsed)

    for earlier, later in zip(ordered, ordered[1:], strict=False):
        delta = analyse_revision(
            collect_plan_issues(parsed[earlier], criteria_tuple),
            collect_plan_issues(parsed[later], criteria_tuple),
            scope_violations(
                parsed[earlier], parsed[later], parsed[earlier].requirement_ids
            ),
        )
        revisions.append(
            {
                "from_attempt": earlier,
                "to_attempt": later,
                **delta.counts(),
                "resolved_codes": [item.code for item in delta.resolved_errors],
                "introduced_codes": [item.code for item in delta.introduced_errors],
                "scope_codes": [item.code for item in delta.scope_errors],
            }
        )

    regression_free = all(item["regression_free"] for item in revisions)

    if decision == "ACCEPTED":
        decision = final_decision(True, regression_free)

    artifact = {
        "scenario": scenario,
        "instruction": instruction,
        "model": MODEL,
        "prompt_version": prompt_version,
        "goal_id": "EXPENSE-MGMT",
        "started_at": datetime.now(UTC).isoformat(),
        "attempts": attempts,
        "revision_count": len(attempts) - 1,
        "decision": decision,
        "final_plan_digest": final_digest,
        "regression": {
            "revisions": revisions,
            "regression_free": regression_free,
        },
    }

    output.mkdir(parents=True, exist_ok=True)
    (output / "run.json").write_text(json.dumps(artifact, indent=2) + "\n")

    for record in attempts:
        (output / f"attempt-{record['attempt']}-raw.txt").write_text(
            record["raw_response"]
        )

    return artifact


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--scenario", required=True, choices=sorted(SCENARIO_INSTRUCTIONS)
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)

    output = args.output or Path("evidence/experiments") / args.scenario
    artifact = run_scenario(args.scenario, output)

    print(
        json.dumps(
            {
                key: artifact[key]
                for key in (
                    "scenario",
                    "model",
                    "decision",
                    "revision_count",
                    "final_plan_digest",
                )
            },
            indent=2,
        )
    )

    for record in artifact["attempts"]:
        print(
            f"  attempt {record['attempt']}: accepted={record['accepted']} "
            f"error={record['validation_error']} "
            f"latency={record['latency_s']}s cost={record['cost_usd']}"
        )

    return 0 if artifact["decision"] == "ACCEPTED" else 1


if __name__ == "__main__":
    sys.exit(main())
