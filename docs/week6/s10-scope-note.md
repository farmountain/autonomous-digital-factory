# Week 6 · S10 scope (not authorized) — decision record

Status: NOT AUTHORIZED. Recording the recommended next milestone and the open
programme-level question so the choice is explicit, not assumed.

## Open question (must be resolved first)

Is Week 6 meant to deliver:

1. a working **controlled-improvement engine** — can propose, evaluate, reject
   and record candidate changes while respecting authority boundaries; or
2. an **empirically validated autonomous learning** capability — additionally
   demonstrates repeatable improvements across diverse tasks with independently
   verified evidence?

S6–S9 advance the first substantially. They do not demonstrate the second.
The completion standard and the acceptance evidence differ, so the decision
changes what S10 must prove.

## Recommended S10 scope (if authorized)

Four evidence classes, never silently mixed:

| Class | Purpose | May establish |
|---|---|---|
| Historical | actual prior executions | provenance, baselines |
| Controlled benchmark | deliberately constructed tasks, documented provenance | repeatability |
| Synthetic | generated cases for evaluator testing | evaluator correctness only |
| Live experimental | newly executed planner runs | candidate comparison |

Deliverables: versioned evidence registry, task taxonomy with coverage gaps, a
small independently reviewable benchmark, evaluator VALID/INVALID/INCONCLUSIVE
tests, cross-task baseline/candidate comparisons, per-case/per-run/per-category
accounting, and no automatic adoption or production promotion.

Preserve the S8 baseline and candidate as immutable historical artifacts.

## Standing invariants (unaffected)

valid run = clean DAG + plan-issue validation; accepted_tasks = tasks of VALID
runs only; cost_per_accepted denominator excludes invalid-run tasks;
absolute adoption gate (any candidate INVALID blocks) is separate from relative
regression. Estimated cost is never reported as reconciled billing.
