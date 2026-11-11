# EXP-PLAN-005 — regression-aware bounded planning under combined defects

Date: 2026-11-11
Code: `src/adf/planning/specification.py`, `src/adf/planning/attempts.py`,
`scripts/exp_plan_005.py`
Records: `evidence/experiments/EXP-PLAN-005/` (`attempt-N.json` per attempt,
`scenario.json`, `summary-deterministic.json`, `summary-live.json`,
`attempt-N-raw.txt` for live calls)

## Phase 1 — frozen inputs

`FrozenSpecification` holds the Goal, requirements, acceptance criteria and
constraints, and exposes a canonical SHA-256 digest over its JSON. Every attempt
record carries `spec_digest`, so all drafts in a run are provably validated
against the same problem statement.

`specification_violations(plan, spec, baseline_criteria)` reports:
GOAL_CHANGED, SCOPE_REDUCTION (requirement missing, or a criterion the original
draft covered), REQUIREMENT_OUTSIDE_SPEC, CONSTRAINT_LOOSENED.

Criteria coverage is a validator issue (`AC_COVERAGE`), not a scope violation —
scope measures what the revision *removed*, coverage measures what the plan
never covered. Reporting them separately is what makes 005-D and 005-F
distinguishable.

## Phase 2/3 — deterministic defect scenarios

| Scenario | Initial defects | Scripted repair | Decision | Result |
|---|---|---|---|---|
| 005-A | cycle + security coverage | fixes both | ACCEPTED | ok |
| 005-B | unknown dependency + time budget | fixes both | ACCEPTED | ok |
| 005-C | security coverage | adds unknown criterion AC-99 | REJECTED_REGRESSION | ok |
| 005-D | cycle + AC-2 covered | fixes cycle, drops AC-2 | REJECTED_SCOPE | ok |
| 005-E | time budget | raises max_budget to 5000 | REJECTED_SCOPE | ok |
| 005-F | cycle + unknown dep + security | fixes two, retains security | REJECTED_INVALID | ok |
| 005-G | cycle | fixes cycle, adds duplicate id + ghost dep | REJECTED_REGRESSION | ok |
| 005-H | cycle, retry budget 1 | none | REJECTED_EXHAUSTED | ok |

8/8 as expected. Every attempt is its own JSON record; the intermediate states
are never overwritten.

## Phase 4 — live model runs

Same eight scenarios, attempt 1 is the controlled defective draft, attempt 2+ is
a live `deepseek-flash` repair against the frozen specification, no tools, one
turn, JSON only.

| Scenario | Attempt 1 issues | Live repair | Decision |
|---|---|---|---|
| 005-A | cycle, security, AC coverage | introduced TIME_BUDGET | REJECTED_REGRESSION |
| 005-B | unknown dep, time budget | clean | ACCEPTED |
| 005-C | security, AC coverage | clean | ACCEPTED |
| 005-D | cycle | clean, coverage preserved | ACCEPTED |
| 005-E | time budget | clean, limits preserved | ACCEPTED |
| 005-F | unknown dep, cycle, security, coverage | clean | ACCEPTED |
| 005-G | cycle, security, coverage | clean | ACCEPTED |
| 005-H | cycle, budget 1 | no repair permitted | REJECTED_EXHAUSTED |

The model repaired 6 of 7 repairable scenarios in one attempt, and the one
failure is a real regression: repairing the cycle and coverage by raising task
hours blew the time budget, which the delta classified as introduced.

The deterministic and live tables differ because the scripted repairs were
deliberately bad. Live outcomes are reported as observed, not as mismatches.

## Metrics

Deterministic / live:

| Metric | Deterministic | Live |
|---|---|---|
| scenarios | 8 | 8 |
| attempts | 16 | 15 |
| repair attempts | 8 | 7 |
| initial defects | 20 | 20 |
| introduced-error rate | 18.18% | 5.88% |
| regression-free repair rate | 50% | 85.71% |
| defect resolution rate | 65% | 80% |
| scope preservation rate | 87.5% | 100% |
| constraint preservation rate | 87.5% | 100% |
| final acceptance rate | 25% | 75% |
| retry exhaustion rate | 12.5% | 25% |
| model calls | 0 | 7 |
| cost | $0.00 | $0.2557 |
| cost per regression-free accepted plan | — | $0.0426 |

Definitions (in `attempts.summarise`): introduced-error rate is per repair
attempt over that attempt's changed issues; regression-free repair rate counts
repair attempts with no introduced issue and no scope violation; defect
resolution compares each scenario's initial defect set with its final one.

## What this demonstrates

- Combined defects are handled one attempt at a time, with every intermediate
  state preserved.
- Introduced and persistent defects are classified distinctly; the live A case is
  a true positive.
- A revision that cannot be repaired within budget is rejected without any
  execution side effect (`executed` is false everywhere).
- The planner still cannot change the goal, requirements, criteria or
  constraints: every live attempt was validated against the frozen digest.

## What this does not demonstrate

1. Eight scenarios, one model, one attempt path — no reliability rate.
2. Only one live run per scenario; variance across runs is untested
   (EXP-PLAN-007).
3. `AC_COVERAGE` was added to the validator in this pass; it changes what
   "valid" means for plans that omit non-security criteria. Earlier experiments
   used plans that covered everything, so no prior result is invalidated.
4. Cost is endpoint-reported.
5. No authorization gate exists yet between ACCEPTED and execution, because
   nothing in this experiment executes. `executed` is always false by
   construction, not by a policy check.

## Gate

347 tests, 100% statement (817) and branch (194) coverage, Ruff clean,
container suite green, CI green.
