# W4-V6 — End-to-end capstone

Date: 2026-11-11
Code: `scripts/week4_v6_capstone.py`, `src/adf/control/{effect,graph}.py`
Evidence: `evidence/week4/v6/capstone.json`

Exit condition under test: prove the business outcome, or stop safely without
pretending it happened.

## Cases

| Case | Plan | Phase | Provider effects | Verifier | Cost |
|---|---|---|---|---|---|
| applied → lost → key expired → restart | controlled | RECONCILIATION_REQUIRED (both) | 1, no resubmission | n/a | $0 |
| live-valid | live DeepSeek | DONE | 5 (1 per task) | ok | $0.0413 |
| live-repair | live DeepSeek, T1↔T2 cycle injected | DONE after 2 attempts | 6 (1 per task) | ok | $0.0793 |
| live-crash-resume | live DeepSeek, interrupted after authorize | DONE | 5, 0 before resume | ok | $0.0874 |

Total live spend: $0.2080 for three runs.

## Scenario 1 — the ambiguity you required

    effect applied → response lost → key expires → process restart

    first attempt  : TIMEOUT_AFTER_COMMIT, query down
    transitions    : SUBMITTED → OUTCOME_UNKNOWN → RECONCILIATION_REQUIRED
    provider       : 1 effect
    restart        : key expired, submit called 0 times
    result         : RECONCILIATION_REQUIRED, still 1 effect, never DONE

No duplicate submission. No `FAILED, 0 effects`. No DONE.

## Scenario 2 — live planner inside the control plane

Per run: live planner proposes, ADF verifier recomputes independently, the run
pauses before authorize with the approved digest, the fixture authenticator and
policy authorize, effects execute through the provider adapter, and final
verification reads provider state before DONE.

The repair run needed two attempts: `CYCLE` and `TIME_BUDGET` from attempt 1,
empty on attempt 2. The model's repair is still validated by ADF, not trusted.

## Scenario 3 — crash between authorization and execution

Both interrupt boundaries are now usable together (`graph.build` no longer
`elif`s one away). After approval the graph stopped with
`authorized=True` and 0 effects; resuming executed each task exactly once and
reached DONE. This is the at-least-once + dedupe path, not a global
exactly-once claim.

## Gates

| Gate | Result |
|---|---|
| Live plan through the full graph | PASS |
| Independent verifier on every candidate | PASS |
| Approval bound to the delivered plan digest | PASS |
| Zero effects before authorization | PASS |
| Effects executed once per task | PASS |
| Final verification reads provider state | PASS |
| Key-expiry ambiguity resolved | PASS |
| Stop-safely path (OUTCOME_UNKNOWN) preserved | PASS |
| V1–V5 regressions | PASS (514 tests) |

## Honest limits

1. Plan shape is model-chosen; task counts differ across runs (5 vs 6), so the
   check is "one effect per executed task", not "N fixed tasks".
2. One model, three runs. No reliability claim.
3. Providers are local SQLite adapters, not real external systems.
4. Identity is the local fixture authenticator; production identity NOT TESTED.
5. Crash injection is at node boundaries, not arbitrary instruction boundaries.

## Gate

514 tests, 99.95% statements (1 unreachable defensive line), 99.4% branches,
Ruff clean, container 514 passed.
