"""Planner contract v1.1 (W4-V2).

Both the deterministic baseline and the live model planner return a
`PlannerOutcome`: a candidate plan plus the provenance of how it was produced.
The graph only ever consumes this object, so the planner implementation is
swappable without touching routing.

A planner never sees control-plane state, the ledger or the authorizer. It
receives the frozen specification, the attempt number and the issues from the
previous attempt.
"""

from __future__ import annotations

import hashlib
import json
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from adf.planning.plan import Plan
from adf.planning.specification import FrozenSpecification

PLANNER_CONTRACT_VERSION = "1.1.0"


class PlannerOutcome(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    plan: Plan | None = None
    raw: str = ""
    prompt_digest: str | None = None
    provider: str | None = None
    model: str | None = None
    cost_usd: float | None = None
    latency_s: float | None = None
    error_code: str | None = None
    error_message: str | None = None

    @property
    def ok(self) -> bool:
        return self.plan is not None


class PlannerProtocol(Protocol):
    def plan(
        self, specification: FrozenSpecification, attempt: int, feedback: list[dict]
    ) -> PlannerOutcome: ...


class CallablePlanner:
    """Adapter for the frozen v1.0.0 contract: (specification, attempt) -> Plan."""

    def __init__(self, function) -> None:
        self.function = function

    def plan(self, specification, attempt, feedback) -> PlannerOutcome:
        return PlannerOutcome(plan=self.function(specification, attempt))


def as_planner(candidate) -> PlannerProtocol:
    if hasattr(candidate, "plan"):
        return candidate
    return CallablePlanner(candidate)


def build_repair_prompt(
    specification: FrozenSpecification,
    attempt: int,
    feedback: list[dict],
    instruction: str = "",
) -> str:
    """The prompt is data; its digest is recorded with every attempt."""

    goal = specification.goal
    lines = [
        "You are a planning engine. Return ONLY a JSON object, no prose, "
        "no code fences.",
        "",
        "Schema:",
        "{",
        '  "goal": string (must equal the frozen goal text exactly),',
        '  "assumptions": [string],',
        '  "requirement_ids": [string],',
        '  "tasks": [{"id": string, "title": string, "description": string,',
        '             "dependencies": [string], "acceptance_criteria_ids": [string],',
        '             "estimated_hours": number > 0, "risk_score": number 0..1}],',
        '  "max_budget": number,',
        '  "max_duration_days": number',
        "}",
        "",
        f"Goal (frozen, copy verbatim): {goal.statement}",
        "Success measures: " + "; ".join(goal.success_measures),
        "Requirements (frozen):",
    ]

    for requirement in specification.requirements:
        criteria = ", ".join(
            criterion.id for criterion in requirement.acceptance_criteria
        )
        lines.append(f"- {requirement.id}: {requirement.description} [{criteria}]")

    lines.append("Acceptance criteria (frozen):")

    for criterion in specification.criteria:
        marker = " (security-critical)" if criterion.security_critical else ""
        lines.append(
            f"- {criterion.id}: given {criterion.given}, when {criterion.when}, "
            f"then {criterion.then}{marker}"
        )

    lines += [
        "",
        "Constraints (frozen): do not change the goal text, do not add or remove",
        "requirements or criteria, do not raise the budget or duration limit.",
        f"max_budget={specification.max_budget}, "
        f"max_duration_days={specification.max_duration_days}",
    ]

    if instruction and attempt == 1:
        lines += ["", instruction]

    if feedback:
        lines.append("")
        lines.append("The previous attempt was rejected by an independent verifier:")

        for item in feedback:
            lines.append(f"- {item.get('code')}: {item.get('message')}")

    return "\n".join(lines)


def prompt_digest(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16]


class LivePlanner:
    """Model-backed planner. The client is injected so failures are testable."""

    def __init__(
        self, client, model: str = "deepseek-flash", instruction: str = ""
    ) -> None:
        self.client = client
        self.model = model
        self.instruction = instruction

    def plan(self, specification, attempt, feedback) -> PlannerOutcome:
        prompt = build_repair_prompt(specification, attempt, feedback, self.instruction)
        digest = prompt_digest(prompt)

        try:
            response = self.client.complete(prompt)
        except Exception as error:  # noqa: BLE001 - provider failures are outcomes
            return PlannerOutcome(
                prompt_digest=digest,
                provider=getattr(self.client, "provider", None),
                model=self.model,
                error_code="PROVIDER_ERROR",
                error_message=f"{type(error).__name__}: {error}",
            )

        base = {
            "raw": response.text,
            "prompt_digest": digest,
            "provider": getattr(self.client, "provider", None),
            "model": self.model,
            "cost_usd": response.cost_usd,
            "latency_s": response.latency_s,
        }

        try:
            payload = extract_json(response.text)
        except ValueError as error:
            return PlannerOutcome(
                **base, error_code="PLAN_PARSE_ERROR", error_message=str(error)
            )

        try:
            plan = Plan(**payload)
        except ValueError as error:
            message = (
                json.dumps(error.errors()[:2])
                if hasattr(error, "errors")
                else str(error)
            )
            return PlannerOutcome(
                **base, error_code="PLAN_SCHEMA_ERROR", error_message=message
            )

        return PlannerOutcome(**base, plan=plan)


def extract_json(text: str) -> dict:
    start, end = text.find("{"), text.rfind("}")

    if start == -1 or end == -1:
        raise ValueError("Response contains no JSON object.")

    return json.loads(text[start : end + 1])
