# W4-V5 — External effect boundary

Date: 2026-11-11
Code: `src/adf/control/{provider,faults,effect}.py`, graph wiring, ledger tables
Evidence: `evidence/week4/v5/fault-matrix.json`

## Contract, not assumption

    SubmitStatus  ACKNOWLEDGED | REJECTED | TIMEOUT | UNKNOWN
    QueryState    EXECUTED | NOT_EXECUTED | UNKNOWN
    Capabilities  supports_idempotency_key, supports_outcome_query,
                  key_ttl_seconds, same_key_{same,different}_request

`ACKNOWLEDGED` is not business success. Only provider evidence (`EXECUTED`,
later independent verification) proves the effect exists. The adapter declares
what it supports; the executor never assumes more.

## Decision table

| Provider evidence | Action |
|---|---|
| executed | reconcile, never resubmit |
| not executed, key valid, budget left | retry |
| unknown / query unavailable / no query support / key expired | OUTCOME_UNKNOWN → RECONCILIATION_REQUIRED |

OUTCOME_UNKNOWN is a real terminal phase: the graph stops before final
verification and the run cannot reach DONE.

## Fault matrix (`fault-matrix.json`)

| Case | Effect state | Provider effects | Transitions |
|---|---|---|---|
| response lost after apply | RECONCILED | 1 | SUBMITTED → RECONCILED |
| timeout before commit | FAILED (retry budget exhausted) | 0 | SUBMITTED → FAILED |
| query unavailable | RECONCILIATION_REQUIRED | 1 | → ACK → OUTCOME_UNKNOWN → RECONCILIATION_REQUIRED |
| provider cannot decide | RECONCILIATION_REQUIRED | 1 | same |
| idempotency key expired | RECONCILIATION_REQUIRED | 0 | SUBMITTED → OUTCOME_UNKNOWN → RECONCILIATION_REQUIRED |
| duplicate acknowledgements | RECONCILED | 1 | ACK → RECONCILED |
| duplicate and delayed | RECONCILED | 1 | SUBMITTED → RECONCILED |
| crash before request | DONE after restart | 4 | four tasks, each once |
| provider without query support | RECONCILIATION_REQUIRED | 1 | → ACK → OUTCOME_UNKNOWN → escalation |

Note case 3: the provider *did* execute (effects=1) while the local query was
down, so the run stops at RECONCILIATION_REQUIRED and a human must reconcile —
it is not silently retried.

## Acceptance gates

| Gate | Result |
|---|---|
| V5-01 protocol decoupled from SQLite adapter | PASS (Protocol + two adapters) |
| V5-02 stable key + request fingerprint | PASS |
| V5-03 same key/request → one effect | PASS |
| V5-04 same key/different request rejected | PASS (ProviderConflict) |
| V5-05 timeout not blindly retried | PASS (query first; retry only on NOT_EXECUTED) |
| V5-06 executed + local confirmation lost → reconcile | PASS |
| V5-07 no query support → OUTCOME_UNKNOWN | PASS |
| V5-08 key expiry → no resubmission (outcome unknown) | PASS |
| V5-09 duplicate/late/out-of-order responses | PASS (dedupe by key) |
| V5-10 reconciliation crash/restart | PASS (escalated → reconciled on restart) |
| V5-11 business state independently verified | PASS (EffectVerifier queries provider) |
| V5-12 invalid/expired/revoked approval → zero effects | PASS (graph refuses before execute) |
| V5-13 effect + transition evidence traceable | PASS (`effect_transitions`) |
| V5-14 V1–V4 regressions | PASS (511 tests) |

## Audit question from W4-V4 — answered

`record_transition` now writes task state and the transition row in one SQLite
transaction; a forced trigger failure rolls both back (test
`test_record_transition_rolls_back_on_failure`). The previous two-write window is
gone.

## Key expiry never proves non-execution

An earlier revision reported `key expired -> FAILED, 0 effects`. That was wrong:
a provider that knows the key may already have applied the effect and lost the
response. Key expiry proves "do not resubmit", nothing more. The conflict path
now escalates to RECONCILIATION_REQUIRED and never resubmits.

## Guarantees vs reality

Controlled SQLite provider:

- idempotency key is honoured forever (no TTL), outcomes are queryable
- apply + confirm can be atomic within one database

Real external providers:

- at-least-once delivery, dedupe depends on the provider honouring the key
- outcomes may be unqueryable or eventually consistent → OUTCOME_UNKNOWN
- no distributed transaction between the provider and the local ledger
- no exactly-once claim across systems

## Honest limits

1. No real external system is contacted; all providers are local adapters.
2. Key expiry is modelled, not enforced by an external service.
3. Reconciliation is a single query; no backoff, no time-based recheck.
4. No compensation for partially applied multi-step effects.
5. Effect transitions are append-only by convention, not tamper-evident.

## Gate

511 tests, 100% statements (2008), 99.96% branches (2 defensive branches left),
Ruff clean, container 511 passed, CI green.
