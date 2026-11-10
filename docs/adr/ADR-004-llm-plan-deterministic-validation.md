# ADF-ADR-004: LLM-generated Plan with Deterministic Validation

## Status

Accepted (Week 2)

## Context

An LLM can draft a plan faster than a human, but it cannot be trusted to certify
one. It can invent infrastructure ("PostgreSQL is already provisioned"), omit a
security task, produce duplicate ids, or reference an acceptance criterion that
does not exist. Week 1 already separated probabilistic generation from
deterministic control (ADR-002); the planning engine applies the same split at
the plan level.

## Decision

1. The LLM is a **candidate generator only**. Its output is parsed into a
   Pydantic `Plan` (`extra="forbid"`, frozen), never executed directly.
2. `validate_plan` is the authority. It rejects duplicate task ids, unknown
   dependencies, cycles, plans without requirements, plans without acceptance
   mapping, references to undefined criteria, uncovered security-critical
   criteria, and plans whose effort exceeds the time budget
   (8-hour day x `max_duration_days`).
3. `run_planning_loop` retries generation up to `PlanningBudget.max_iterations`,
   then returns `REQUIRES_HUMAN_REVIEW`. Generator exceptions propagate to the
   caller instead of being counted as invalid plans.
4. Uncertainty is recorded, not guessed away: `Assumption` carries a
   probability and only `CONFIRMED` requires evidence references;
   `verification_priority` ranks which assumption to test first.
5. Human approval is required whenever validation is exhausted, whenever a
   security-critical criterion is uncovered, and before execution (Week 3).

## Alternatives

1. **Trust the LLM's plan** — rejected: schema-valid JSON is not a valid plan.
2. **Validate with a second LLM** — rejected: probabilistic review cannot be
   the verdict; it can only advise.
3. **Free-form JSON with ad-hoc checks** — rejected: no stable contract, no
   `extra="forbid"`, silent field drift.

## Rationale

Any rule that matters must fail deterministically and be covered by a test.
A model may propose; only code may accept.

## Consequences

- The generator's prompt must produce the exact schema; schema errors surface
  as generator failures, not retries.
- The validator encodes policy (effort budget, security coverage), so policy
  changes are code changes with tests.
- The loop is bounded: a stubborn model cannot burn unbounded budget.

## Validation

- `tests/test_plan_validator.py` — duplicate ids, unknown dependency, cycle,
  missing requirements, missing acceptance mapping, unknown criterion,
  uncovered security criterion, over-budget plan.
- `tests/test_plan_loop.py` — first-pass success, acceptance on a later attempt,
  exhausted budget, generator exceptions propagating.
- `tests/test_planning_assumptions.py` — confirmed assumptions need evidence.
- `tests/test_expense_capstone.py` — the reference plan validates; weakened
  variants are rejected.
