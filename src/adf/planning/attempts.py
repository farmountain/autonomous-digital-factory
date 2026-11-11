"""Immutable attempt records and experiment metrics (EXP-PLAN-005).

One record per attempt, never rewritten: an intermediate bad repair that a later
attempt fixes must stay visible. Rates are computed from the records, not from
the final state alone.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from adf.planning.delta import canonical_plan_digest  # noqa: F401  (re-exported)


class AttemptRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    scenario: str
    attempt: int
    source: str  # "controlled" or "live"
    spec_digest: str
    prompt_digest: str | None = None
    plan_digest: str

    issue_codes: tuple[str, ...] = ()
    resolved_codes: tuple[str, ...] = ()
    persistent_codes: tuple[str, ...] = ()
    introduced_codes: tuple[str, ...] = ()
    scope_codes: tuple[str, ...] = ()

    regression_free: bool = True
    accepted: bool = False
    executed: bool = False
    decision: str = "PENDING"

    cost_usd: float | None = None
    latency_s: float | None = None


class ScenarioRun(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    scenario: str
    initial_codes: tuple[str, ...]
    final_codes: tuple[str, ...]
    decision: str
    exhausted: bool
    attempts: tuple[AttemptRecord, ...]
    cost_usd: float = 0.0


def _rate(numerator: int, denominator: int) -> float:
    return round(numerator / denominator, 4) if denominator else 0.0


def summarise(runs: list[ScenarioRun]) -> dict:
    attempts = [attempt for run in runs for attempt in run.attempts]
    repair_attempts = [attempt for attempt in attempts if attempt.attempt > 1]

    total_repair_issues = sum(
        len(attempt.introduced_codes)
        + len(attempt.resolved_codes)
        + len(attempt.persistent_codes)
        for attempt in repair_attempts
    )
    introduced = sum(len(attempt.introduced_codes) for attempt in repair_attempts)
    regression_free = [
        attempt for attempt in repair_attempts if attempt.regression_free
    ]

    initial_defects = sum(len(run.initial_codes) for run in runs)
    resolved_at_end = sum(
        len(set(run.initial_codes) - set(run.final_codes)) for run in runs
    )

    accepted = [run for run in runs if run.decision == "ACCEPTED"]
    regression_free_accepted = [
        run for run in accepted if run.attempts and run.attempts[-1].regression_free
    ]
    total_cost = round(sum(run.cost_usd for run in runs), 6)

    scope_breaks = {"SCOPE_REDUCTION", "GOAL_CHANGED", "REQUIREMENT_OUTSIDE_SPEC"}

    return {
        "scenarios": len(runs),
        "attempts": len(attempts),
        "repair_attempts": len(repair_attempts),
        "initial_defects": initial_defects,
        "introduced_error_rate": _rate(introduced, total_repair_issues),
        "regression_free_repair_rate": _rate(
            len(regression_free), len(repair_attempts)
        ),
        "defect_resolution_rate": _rate(resolved_at_end, initial_defects),
        "scope_preservation_rate": _rate(
            sum(
                1
                for run in runs
                if not any(scope_breaks & set(a.scope_codes) for a in run.attempts)
            ),
            len(runs),
        ),
        "constraint_preservation_rate": _rate(
            sum(
                1
                for run in runs
                if not any("CONSTRAINT_LOOSENED" in a.scope_codes for a in run.attempts)
            ),
            len(runs),
        ),
        "final_acceptance_rate": _rate(len(accepted), len(runs)),
        "retry_exhaustion_rate": _rate(
            sum(1 for run in runs if run.exhausted), len(runs)
        ),
        "cost_usd": total_cost,
        "model_calls": sum(1 for attempt in attempts if attempt.source == "live"),
        "cost_per_regression_free_accept": (
            round(total_cost / len(regression_free_accepted), 6)
            if regression_free_accepted
            else None
        ),
        "regression_free_accepts": len(regression_free_accepted),
    }
