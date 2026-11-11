# W4-V3 — Crash injection, recovery and effect reconciliation

Date: 2026-11-11
Code: `src/adf/control/{crash,ledger,task_state,graph}.py`
Evidence: `evidence/week4/v3/crash-matrix.json`,
`docs/evidence/53-week4-v3-recovery.md`

## Two layers, on purpose

    sink_steps   the effect was applied (append-only, one row per step)
    effects      the effect is CONFIRMED in the control plane

The old ledger collapsed both into one write, so "effect landed, confirmation
lost" was indistinguishable from "nothing happened". Now a crash between the
layers leaves the sink ahead, which is exactly OUTCOME_UNKNOWN, and recovery
reconciles instead of re-applying.

Task states: PLANNED → STARTED → EFFECT_CONFIRMED → VERIFIED, with STARTED →
OUTCOME_UNKNOWN → RECONCILIATION_REQUIRED → EFFECT_CONFIRMED. Illegal moves
raise. STARTED is never treated as success.

## Crash matrix (all 8 pass, `crash-matrix.json`)

| ID | Crash point | State before resume | After resume |
|---|---|---|---|
| V3-01 | before task | 0 confirmed, sink 0 | DONE, 4 effects |
| V3-02 | before effect | 0 confirmed, sink 0 | DONE, 4 effects |
| V3-03 | after effect, before ledger | 0 confirmed, sink 1 (T1) | DONE, 4 effects, T1 RECONCILED |
| V3-04 | after ledger, before checkpoint | 1 confirmed, 1 effect | DONE, 4 effects, T1 VERIFIED (not re-run) |
| V3-05 | between tasks | 1 confirmed | DONE, 4 effects |
| V3-06 | mid multi-step (T2, 3 steps) | 1 confirmed, T2 sink 1/3 | DONE, T2 completed from step 2 |
| V3-07 | before final verification | 4 confirmed | DONE, verification re-run only |
| V3-08 | during recovery | sink 1, unconfirmed | DONE, confirmed once, no duplicate step |

Every scenario restarts with the same thread id and the same on-disk ledger and
checkpoint files, so the restart is real (new objects, new connections), not a
re-invocation in memory.

## What the controlled sink guarantees

- `record_atomic` writes sink steps and the confirmed effect in one SQLite
  transaction; a forced failure rolls both back (test
  `test_atomic_record_rolls_back_the_sink_when_confirmation_fails`).
- Because the sink is local, reconciliation can always read it: if the sink is
  complete and the ledger is not, the effect is confirmed, not retried.
- Duplicate logical effects are prevented by
  `sha256(run_id | task_id | plan_digest)` plus per-step keys.

## What it does not guarantee

1. **No exactly-once claim for external systems.** A remote API cannot share a
   transaction with the local ledger. The honest guarantee there is at-least-once
   delivery with idempotency keys supplied by the provider, plus reconciliation;
   if the provider has no such key, the outcome is OUTCOME_UNKNOWN until a
   separate read-back proves the state.
2. **No compensation.** A multi-step task resumes forward; it does not undo
   completed steps. Compensation is Week 5 work.
3. **Single-process crash injection.** Crashes are raised at named points. A real
   SIGKILL between any two instructions is a superset of these points; the sink
   and ledger are the durable evidence either way.
4. **Reconciliation requires a readable sink.** If the sink itself is
   unavailable, the run must stop at RECONCILIATION_REQUIRED, not guess.

## AC-11

PASS for the controlled sink at all eight boundaries. Completed work survives
restart, uncertain outcomes are reconciled before retry, repeated recovery adds
no effects, and final verification runs on recovered evidence.

## Gate

457 tests, 100% statement (1462) and branch (336) coverage, Ruff clean,
container 457 passed, CI green.
