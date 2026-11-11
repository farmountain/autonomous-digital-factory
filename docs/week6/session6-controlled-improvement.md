# Week 6 · Session 6 — Controlled Self-Improvement

Status: implemented offline; no production promotion. Baseline: `f5dc4ef`
(Week 5 frozen at `80ecb98`).

## Dependency gap (read first)

Week 6 Days 1–5 were never implemented in this repository: there was no
`src/adf/evaluation`, no benchmark, no memory layer and no ADR-018…023. This
session adds only the minimum evaluation substrate Session 6 needs and states
that plainly. No Day 1–5 claim is made.

## Architecture

    evidence (read-only, digest-bound)
      -> evaluation (quality, cost, failure classes; hard gates)
      -> hypothesis (falsifiable, threshold-versioned)
      -> candidate (digest-bound; protected controls refused)
      -> offline experiment (budget-bounded, all runs recorded)
      -> regression (fixed denominator, hard gates)
      -> approval (digest-bound, independent reviewer)
      -> APPROVED candidate  (deployment_allowed = false)

## Lifecycle

OBSERVED → HYPOTHESIS_CREATED → CANDIDATE_CREATED → EXPERIMENT_READY →
EXPERIMENT_RUNNING → EXPERIMENT_COMPLETED → EVALUATED →
REGRESSION_PASSED/FAILED → AWAITING_APPROVAL → APPROVED/REJECTED/HELD.
EXPERIMENT_RUNNING → APPROVED and REGRESSION_FAILED → APPROVED are illegal, and
there is no PRODUCTION_DEPLOYED state.

## Controls

- Fixed denominator; hidden failures, omitted interventions and
  INCONCLUSIVE→PASSED are detected.
- Dataset/criteria digests, evaluator version, evaluator≠executor.
- Approval binds candidate digest, experiment, evaluation, baseline, benchmark
  and evaluator versions; mutation invalidates it; self-approval denied.
- Experiments refuse production tools and stop on run/time/cost budget.
- Evaluation results are insert-only and idempotent per (evidence, evaluator).

## Evidence

tests/test_evaluation_engine.py (16), tests/test_regression.py (11),
tests/test_learning_lifecycle.py (21), tests/test_reward_hacking.py (12),
tests/test_learning_edges.py (10).

## Limitations

1. No ADF-50 benchmark; the regression gate is exercised with synthetic arms.
2. No real experiment executed against a live planner; the runner is tested with
   scripted executors.
3. No time enforcement of budgets: elapsed time is supplied by the caller.
4. Cost is estimated, not reconciled with provider billing.
5. No memory layer, no HipCortex integration, no strategy learning — out of scope.
6. Single-tenant store only; this proves nothing about PostgreSQL RLS.
7. No statistical significance; small samples are labelled exploratory.
