# EXP-PLAN-004 — regression-aware bounded planning

Date: 2026-11-11
Modules: `src/adf/planning/delta.py`, `src/adf/planning/validator.py` (issue
extraction), `scripts/regression_delta_experiment.py`,
`scripts/live_planner_experiment.py` (scope gate)
Records: `evidence/delta/EXP-PLAN-004/run.json`,
`evidence/experiments/EXP-PLAN-002-delta/`,
`evidence/experiments/EXP-PLAN-002-scope-gate/`

## Mechanism

    ValidationIssue:  code, requirement_id, criterion_id, task_id, severity, message
    identity()     = (code, requirement_id, criterion_id, task_id)
                     message and severity excluded, so rewording is not a new defect

    introduced = revised - original
    resolved   = original - revised
    persistent = original ∩ revised

    scope_violations():
      GOAL_CHANGED          revision rewrote the goal statement
      SCOPE_REDUCTION       dropped a requirement, or an acceptance criterion
                            that the original draft covered
      CONSTRAINT_LOOSENED   raised max_budget or max_duration_days

Both drafts are validated by the same `collect_plan_issues` against the same
criteria tuple, in one process — no validator version drift between drafts.

`validate_plan` keeps its old contract: same messages, same exception types
(`DependencyCycleError` for cycles), 313 pre-existing tests unchanged.

## Controlled mutations (deterministic, no model)

| Case | Result |
|---|---|
| cycle removed by revision | resolved `CYCLE`, introduced none, regression-free |
| revision adds unknown dependency | introduced `UNKNOWN_DEPENDENCY`, not regression-free |
| cycle fixed, security gap retained | resolved `CYCLE`, persistent `SECURITY_COVERAGE` |
| revision drops a requirement | scope `SCOPE_REDUCTION` (requirement R2) |
| revision deletes the task carrying AC-SEC | scope `SCOPE_REDUCTION` (criterion AC-SEC) |
| revision rewrites the goal | scope `GOAL_CHANGED` |
| revision raises the budget | scope `CONSTRAINT_LOOSENED` |
| retry budget exhausted (2 attempts) | REJECTED, attempts=2, executed=false |

All eight pass; `evidence/delta/EXP-PLAN-004/run.json` is the recorded run.

## Live finding (the reason this matters)

The cycle scenario was re-run twice with delta recording:

| Run | Attempt 1 | Attempt 2 | Delta | Decision |
|---|---|---|---|---|
| EXP-PLAN-002-delta | cycle | validates | resolved `CYCLE`, introduced none, scope `GOAL_CHANGED` | ACCEPTED by validate_plan, flagged by delta |
| EXP-PLAN-002-scope-gate | cycle | validates | resolved `CYCLE`, scope `GOAL_CHANGED` + `CONSTRAINT_LOOSENED` | REJECTED_SCOPE |

Attempt 1 goal ended "...idempotent writes and authorization-aware reporting";
attempt 2 dropped "idempotent writes" and reworded the rest. In the second run
the model also widened a constraint. Both drafts pass `validate_plan`; only the
delta shows that the model made the plan valid by making it smaller.

The live experiment now refuses that: `final_decision(accepted, regression_free)`
returns `REJECTED_SCOPE` when a revision changes the goal, drops coverage or
loosens a constraint. Acceptance is no longer equivalent to "the validator
stopped complaining".

## Honest limits

1. `GOAL_CHANGED` compares the goal string exactly. A harmless punctuation
   difference would be flagged; a substantive change is what happened in both
   live runs, but the rule is strict rather than semantic.
2. `run.json` records issue codes and counts; the goal texts are in the raw
   attempt files, not in the delta record. A future revision should store the
   before/after goal text in `scope_errors`.
3. Two live runs of one scenario is an anecdote, not a rate — EXP-PLAN-007
   (repeatability) is still open.
4. The controlled cases are hand-built; they prove the mechanism, not the
   model's tendency to regress. The live runs give the first evidence of that
   tendency: 2/2 rewrote the goal while repairing.

## Gate

328 tests, 100% statement (711) and branch (180) coverage, Ruff clean,
container suite green, CI green.
