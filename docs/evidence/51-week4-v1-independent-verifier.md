# W4-V1 — Independent verifier

Date: 2026-11-11
Code: `src/adf/verifier/{contract,independent,adapters,__main__}.py`,
`src/adf/control/graph.py` (verify_node now delegates)
Evidence: `evidence/week4/verifier-corpus.json` (differential corpus below)

## What changed

Before: `verify_node` called the planner's own `collect_plan_issues` and
`specification_violations`. The verifier was independent of the model, not of the
validation code.

After: `verify_node` calls `adf.verifier`, which re-derives every rule from
`(specification, serialized plan, claimed digests)`. It imports no validator,
no graph helper and no delta module — it uses `networkx` directly.

Independence levels:

| Level | Status | How |
|---|---|---|
| L1 process isolation | Done | `python -m adf.verifier`, JSON on stdin/stdout; `SubprocessVerifier` used by the control plane in tests |
| L2 data isolation | Done | `VerifierRequest` carries only specification, plan and the two claimed digests |
| L3 logic independence | Done | separate implementation; shared schemas only |

## Verifier contract

    VerifierRequest  specification, plan, plan_digest, spec_digest
    VerifierResult   ok, issues[], checks_run[], plan_digest, spec_digest, version

Checks, in order: plan_digest, spec_digest, structure, graph, scope, coverage,
budget. Issue codes: PLAN_DIGEST_MISMATCH, SPEC_DIGEST_MISMATCH, NO_TASKS,
MALFORMED_TASK, TASK_ID_INVALID, DUPLICATE_TASK_ID, TASK_HOURS_INVALID,
TASK_RISK_INVALID, UNKNOWN_DEPENDENCY, SELF_DEPENDENCY, CYCLE, GOAL_CHANGED,
SCOPE_REDUCTION, REQUIREMENT_OUTSIDE_SPEC, UNKNOWN_CRITERION, AC_COVERAGE,
SECURITY_COVERAGE, TRACEABILITY, CONSTRAINT_LOOSENED, TIME_BUDGET.

The verifier is stricter than the planner's validator in one respect: it checks
that a referenced criterion belongs to a requirement the plan lists
(TRACEABILITY). The differential test is therefore one-directional — planner
rejects ⇒ verifier rejects; verifier accepts ⇒ planner accepts.

## Required independence tests

| # | Test | Result |
|---|---|---|
| 1 | Planner validator monkeypatched to accept everything; cyclic plan | planner says valid, verifier says CYCLE — PASS |
| 2 | Verifier `_check_graph` monkeypatched to return nothing; independent oracle walks the edges | oracle sees the cycle, verifier misses it — discrepancy detected |
| 3 | Plan mutated after acceptance (hours 2 → 99) | PLAN_DIGEST_MISMATCH + rejection |
| 4 | Missing requirement, duplicate task, altered serialized shape | SCOPE_REDUCTION / DUPLICATE_TASK_ID / PLAN_DIGEST_MISMATCH |
| 5 | Verifier input immutability and contract surface | inputs unchanged; request has exactly four data fields |

Plus: self-dependency, unknown dependency, empty task list, malformed task
records (bad id, hours, risk), unknown criterion, security coverage, traceability,
budget and duration limits, reordered tasks still valid.

## Process isolation

`SubprocessVerifier` spawns `python -m adf.verifier`. Two tests cover it
(valid plan accepted, cycle rejected), and one control-plane test runs the whole
graph with the subprocess verifier: the plan is repaired, then refused for
missing approval, with zero ledger effects.

## Control plane

`ControlPlane(..., verifier=...)` defaults to `InProcessVerifier`. The graph no
longer imports `adf.planning.validator` or `specification_violations`; grep:

    src/adf/control/graph.py: no collect_plan_issues, no specification_violations

## Honest limits

1. Process isolation runs the same Python environment; it is not a sandbox and
   does not prevent a compromised interpreter from lying.
2. Both implementations are mine; an independent *author* would catch
   shared misunderstandings that a code-level split cannot.
3. The verifier trusts the schemas (`Plan`, `FrozenSpecification` shapes) —
   L2 allows shared schemas, and that is a deliberate boundary.
4. Differential coverage is a hand-built corpus, not generated fuzzing.

## Gate

419 tests, 100% statement (1228) and branch (284) coverage, Ruff clean,
container suite green, CI green.
