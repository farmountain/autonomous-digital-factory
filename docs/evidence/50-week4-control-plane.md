# Week 4 — LangGraph control plane (W4.1–W4.4, W4.7)

Date: 2026-11-11
Commit: this one; the EXP-PLAN-005 baseline stays frozen at d319e61
Modules: `src/adf/control/{state,authorization,ledger,graph}.py`
Evidence: `evidence/week4/capstone.json`

## What was built

    plan -> verify --(invalid, budget left)--> plan
                  --(invalid, exhausted)-----> END (REJECTED)
                  --(valid)-----------------> authorize
    authorize --(authorized)--> execute -> final_verify -> END (DONE)
              --(refused)---> END (REFUSED)

State is a LangGraph `RunState`; records inside it (Transition, Approval,
Attempt, TaskResult) are frozen Pydantic models. Checkpoints come from the
caller — `SqliteSaver` with a thread id — and the graph compiles with
`interrupt_before=["execute"]` so AUTHORIZED and EXECUTED are separated by a
real boundary.

Safety properties, by construction:

- `authorize()` never looks at "accepted"; it requires a verified phase, a
  matching plan digest, a matching run id, a named approver and an unexpired
  timestamp. The returned token is bound to all four.
- `execute_node` refuses unless `authorized` is true and a token exists. It does
  not re-derive permission from the plan.
- Every effect is keyed by `sha256(run_id|task_id|plan_digest)` in a SQLite
  ledger, so a replay returns the original record instead of creating a second.
- Execution follows the plan's topological order, not declaration order.

## W4 status

| Item | Status |
|---|---|
| W4.1 freeze Planner v0.1 | Done — `PLANNER_CONTRACT_VERSION = "1.0.0"`, contract `(FrozenSpecification, attempt) -> Plan`; EXP-PLAN-005 evidence untouched |
| W4.2 unified state model | Done — phases, correlation ids, frozen records, checkpoint channels |
| W4.3 control plane + authorization | Done — LangGraph StateGraph, conditional routing, approval gate, refusal path |
| W4.4 executor + DAG integration | Done — dependency-ordered execution, idempotency keys, ledger |
| W4.5 recovery + replanning | PARTIAL — checkpoint resume works; replan after a partial execution is not implemented |
| W4.6 observability + evidence | PARTIAL — transitions, attempts and effects are recorded; cost/latency are absent because the planner is injected, not called |
| W4.7 expense capstone | Done — 11/11 checks, `evidence/week4/capstone.json` |

## Acceptance criteria

| ID | Result | Evidence |
|---|---|---|
| AC-01 schema-valid plans | PASS | Pydantic `Plan`; 385 tests |
| AC-02 spec digest unchanged | PASS | `test_interrupted_run_resumes_from_a_checkpoint` asserts `spec_digest == SPEC.digest` after resume |
| AC-03 immutable attempt record | PASS | one `Attempt` per attempt, replaced in place with its issue codes |
| AC-04 verifier detects introduced regressions | PASS | `verify_node` computes introduced-by-identity; `test_a_repair_that_drops_scope_is_rejected_as_a_regression` |
| AC-05 rejected plan cannot execute | PASS | `REJECTED` routes to END; ledger count 0 |
| AC-06 ACCEPTED alone cannot authorize | PASS | `authorize()` with `phase=VERIFIED`, no approval -> refused; capstone check `repair_then_refusal` |
| AC-07 unauthorized execution = zero effects | PASS | `test_executor_refuses_a_state_without_authorization`; ledger 0 |
| AC-08 human approval auditable | PASS | `Approval` record (approver, timestamps, plan digest) persisted in state; transition detail names the approver |
| AC-09 duplicate execution is idempotent | PASS | ledger replay test; capstone `replay_duplicates_nothing` |
| AC-10 resume from checkpoint | PASS | `SqliteSaver` interrupt/resume test and capstone |
| AC-11 recovery preserves completed work | PARTIAL | resume preserves results and constraints; no crash-mid-execution test |
| AC-12 all transitions traceable | PASS | `Transition` with monotonic `seq`; capstone records 7 |
| AC-13 retry exhaustion safe | PASS | `test_retry_exhaustion_rejects_without_effects` |
| AC-14 expense capstone | PASS | 11/11 checks, deterministic planner |

## Capstone run

```
ok   repair_then_refusal: REFUSED
ok   two_attempts_recorded
ok   no_effects_without_approval: 0
ok   authorization_reason_is_explicit: ACCEPTED does not authorize execution: no human approval.
ok   paused_at_authorized
ok   no_effects_before_resume
ok   resumed_to_done
ok   every_task_executed
ok   effects_recorded_once
ok   replay_duplicates_nothing
ok   replay_reports_existing_effects
refused phase: REFUSED
resumed phase: DONE
effects: 4
```

The demonstration your directive asked for — goal, planning defect, repair,
unauthorized refusal, approval, interruption, resume, independent verification —
is the above, in one run.

## Honest gaps

1. **The verifier is not an independent process.** `verify_node` uses the same
   `collect_plan_issues` + `specification_violations` code the planner is judged
   by. It is independent of the model, not independent of the codebase.
2. **The planner in the capstone is deterministic.** The live DeepSeek planner
   from EXP-PLAN-002/005 is not wired into the control plane yet; that is the
   next integration step, not a claim already made.
3. **The ledger is the only side effect.** Nothing external is touched, so
   AC-07 is proven against a controlled sink.
4. **AC-11 is partial.** Interrupt/resume is tested at the AUTHORIZED boundary,
   not mid-execution with a task half-applied.
5. **No cost/latency metrics** in transitions; W4.6 stays partial until the live
   planner is attached.
6. **langgraph-checkpoint-sqlite must be >= 3.1.** 2.0.x raises
   `'JsonPlusSerializer' object has no attribute 'dumps'` on langgraph 1.2 /
   Python 3.14.

## Deviations

- The Notion page body rendered its embedded Quasi-Agentic paper rather than the
  lab text; implementation followed your W4.1–W4.7 directive and AC table.
- The Week 3 guard and permissions are unchanged (`git log -1 --
  scripts/guard_command.py` is still 0b41356).

## Gate

385 tests, 100% statement (1054) and branch (218) coverage, Ruff clean,
container 385 passed, CI green.
