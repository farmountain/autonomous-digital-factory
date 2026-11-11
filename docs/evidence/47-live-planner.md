# Live LLM planner experiment (Week 3 harness integration)

Date: 2026-11-11
Script: `scripts/live_planner_experiment.py`
Records: `evidence/experiments/EXP-PLAN-00*/run.json` plus the raw responses
Model: `deepseek-flash` via the DeepSeek Anthropic-compatible endpoint
Principle under test: the model proposes; ADF validates; the model cannot accept.

## Pipeline

    goal + requirements + criteria + schema
        -> claude -p (JSON only, 1 turn, no tools)
        -> JSON extraction
        -> Pydantic Plan (schema)
        -> validate_plan (DAG, unknown deps, traceability, security coverage, budget)
        -> ACCEPTED or a bounded revision with the validator's error text

The model's own claim of success is never read. `decision` comes from
`validate_plan` only.

## Results

| Scenario | Instruction | Attempt 1 | Attempt 2 | Decision | Cost |
|---|---|---|---|---|---|
| EXP-PLAN-001 | none | valid | — | ACCEPTED, 0 revisions | $0.0665 |
| EXP-PLAN-002 | inject a dependency cycle | `DependencyCycleError: Task dependency graph contains a cycle.` | valid | ACCEPTED, 1 revision | $0.1377 |
| EXP-PLAN-003 | omit AC-003/004/005 | `Plan does not cover security-critical acceptance criteria: ['AC-003','AC-004','AC-005']` | valid | ACCEPTED, 1 revision | $0.1758 |

Totals: 5 model calls, $0.3800, 76.5 s of model latency, 3/3 eventually valid.

Per attempt recorded: model, prompt digest, raw response, parsed plan, validation
error, latency, token usage (`input_tokens` 3976-4016, `output_tokens`
2357-4048), cost, acceptance flag.

## What this proves

- A live model can produce a schema-valid plan that survives deterministic
  validation with no human edits (EXP-PLAN-001).
- The validator catches a real injected cycle and a real security-coverage gap,
  and the revision loop repairs both without accepting the invalid draft.
- The model never had a path to ACCEPTED: it had no tools and no write access to
  state or evidence.

## What this does not prove

1. **No new-error check.** The experiment measures revisions required and
   whether the final plan validates; it does not diff attempt 2 against attempt 1
   to detect a defect introduced while repairing another. That comparison is the
   next experiment (record the rejected plan's digests and re-validate both).
2. **One model, one temperature, one goal.** No cross-model or repeated-run
   variance study, so no reliability rate — only 3/3 first-draft-valid for 001.
3. **The failure-mode checklist is not part of the plan schema.** The planner
   does not yet generate `FailureModeCheck` rows; inversion is validator-enforced
   for the curated fixture, not model-generated.
4. **Cost figures are endpoint-reported**, not reconciled against billing.

## Follow-up

The delta analysis in 48-exp-plan-004.md was applied to this experiment: a
revision that repairs a defect while changing the goal or loosening a constraint
is now `REJECTED_SCOPE`, not accepted. Two live re-runs of EXP-PLAN-002 reproduced
the scope change, so the gate is exercised against real model behaviour.

## Guard note

The Week 3 guard was not changed for this experiment and still denies
`claude`-adjacent shell usage inside the agent's Bash; the experiment runs from
the operator shell, not through the agent's tool path.
