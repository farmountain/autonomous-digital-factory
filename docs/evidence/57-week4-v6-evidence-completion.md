# W4-V6 evidence completion — every mandatory scenario, fully traced

Date: 2026-11-11
Supersedes: `evidence/week4/v6/capstone-v1.json`
  sha256 `86b04c85c2c334f09787ae45dded19c4339bf0f0e1c08c52fdbf5dd0b52779c0`
Artifact: `evidence/week4/v6/capstone.json`
  sha256 `84fc85cd…` (rewritten after the expired-key accounting correction)
Runs: `evidence/week4/v6/runs/<case>/{plan,verification,trace}.json`

## Why the live runs were re-executed

The v1 harness wrote aggregates only. It discarded the plan, approval, task and
effect identifiers — and the SQLite ledgers lived in temporary directories that
no longer exist. Traceability cannot be reconstructed from aggregates, so the
three live scenarios were re-run with durable capture. That is a harness defect,
not a new experiment: same scenarios, same model, same graph.

Additional live spend this round: $0.2052 across the three traced runs in the
final generation (plus earlier attempts lost to harness crashes and an
intermediate regeneration: about $0.19). The live tier ran more than once while
the harness was being corrected; both generations are in git, nothing was
erased, and this document describes the final one:

    earlier generation  repair e686e628…, crash 0dce49b0…  (commit fd97f28)
    final generation    repair 1f9752df…, crash e8aefb72…  (this artifact)

## Scenario matrix

| Scenario | Evidence | Verdict |
|---|---|---|
| live_valid | DONE, 5 tasks, 5 effects, verifier ok, $0.0372 | PASS |
| live_repair | CYCLE + TIME_BUDGET then clean, DONE, 5 tasks, $0.0756 | PASS |
| live_crash_resume | authorized with 0 effects, resumed to DONE, 5 tasks, $0.0924 | PASS |
| approval_refusal | REFUSED, 0 effects | PASS |
| approval_replay | source DONE/4 effects; replay REFUSED ("Approval belongs to a different run"), 0 effects | PASS |
| expired_approval | REFUSED, 0 effects | PASS |
| provider_response_lost | RECONCILED, 1 effect, 1 submit | PASS |
| provider_outcome_unknown | phase OUTCOME_UNKNOWN, never DONE | PASS |
| query_unavailable | 1 effect applied, 1 submit, query error recorded, RECONCILIATION_REQUIRED | PASS |
| expired_key_after_applied_effect | 1 original effect, 0 additional, 0 recovery submits, RECONCILIATION_REQUIRED | PASS |
| mid_task_recovery_regression | `evidence/week4/v3/crash-matrix.json`, 8/8 | PASS |

## Expired key: an effect is remembered, not erased

An earlier version of this scenario fabricated a SUBMITTED ledger row and never
had the provider apply anything, so it reported `0 effects`. That proved nothing
about remembering an already-caused effect. The scenario now does the real thing:

    apply        TIMEOUT_AFTER_COMMIT; query is down
    provider     1 effect (the effect really happened)
    ledger       SUBMITTED -> OUTCOME_UNKNOWN -> RECONCILIATION_REQUIRED, attempts=1
    restart      key expired; recovery calls submit 0 times
    provider     1 effect (still 1: nothing new created, nothing forgotten)
    state        RECONCILIATION_REQUIRED
    provider query for the key returns EXECUTED

The two observations are separate fields, because they are not the same thing:

    runtime_query_outcome    ProviderUnavailable: outcome query no longer
                             available for this key
    runtime_query_blocked    True
    diagnostic_only          True
    diagnostic_provider_state EXECUTED  (read from the provider store directly,
                             after the runtime stopped)

The runtime asked and was refused. `EXECUTED` is a diagnostic inspection of the
provider database, which is precisely how we know the effect really happened
while the control plane correctly refuses to call it verified. If the runtime
ever received EXECUTED and still stayed in RECONCILIATION_REQUIRED, `evaluate()`
fails that as unexplained.

Counts are separate fields, not one ambiguous number:

    provider_effects_after_apply           1
    provider_effects_total                 1
    additional_effects_during_recovery     0
    recovery_submit_calls                  0
    diagnostic_provider_state              EXECUTED (diagnostic only)

`evaluate()` fails if the total drops to 0 ("original applied effect disappeared
from accounting"), if any additional effect appears, if recovery submits, or if
the state leaves reconciliation. Regression tests cover each of those four.

## Query unavailable: success and failure are both unproven

    provider     1 effect applied before the timeout
    submit       1 call (no blind retry)
    query        ProviderUnavailable: query down
    state        RECONCILIATION_REQUIRED

The control plane cannot claim DONE (no verified outcome) or FAILED (the effect
may have happened). `evaluate()` fails this scenario if no applied effect is
recorded, if it retried, or if the query failure is not evidenced.

## Traceability

`live-valid` (abridged; the full record is in `runs/live-valid/trace.json`):

    run_id            RUN-V6-LIVE-VALID
    spec_digest       628a48d2…a125
    plan_digest       43130d8d… (plan.json, sha recorded)
    approval_id       APR-RUN-V6-LIVE-VALID
    approval_digest   sha256(binding_payload) — no signature, no secrets
    approval_binding  run_id + plan_digest + specification_digest + decision
                      + scope + policy_version + expires_at
    tasks             5 × {task_id, 3 task_transition_ids, effect key,
                         2 effect transition ids, provider_outcome=VERIFIED}
    verification      verification.json (path + file), ok=true

All three runs are traced, not only live-valid:

| Run | Trace sha256 | Tasks | Effects |
|---|---|---|---|
| live-valid | d458d189… | 5 | 5 |
| live-repair | 27f012cf… | 5 | 5 |
| live-crash-resume | 98d0d77c… | 5 | 5 |

`test_every_live_trace_is_complete_and_secret_free` walks all three and asserts
run_id, spec/plan digests, approval id and digest, binding equality, task ids,
effect keys, transition ids, provider outcome, an existing verification file,
and the absence of signature/token/secret markers.

Every task shows PLANNED → STARTED → EFFECT_CONFIRMED → VERIFIED, and every
effect shows SUBMITTED → PROVIDER_ACKNOWLEDGED → RECONCILED → VERIFIED. A
reviewer can walk specification → plan → approval → task → effect → provider
evidence → verification without trusting a sentence in this document.

## How the verdict is derived

`evaluate()` returns a failure list; `overall` is `not failures`. It fails when:

- a mandatory scenario is absent, or its own `passed` is not true;
- a refusal or expired approval produced an effect;
- an approval replay produced an effect;
- an unknown outcome reached DONE;
- an expired key is recorded as FAILED or DONE, leaves reconciliation, loses
  the original effect, creates an additional effect, or resubmits;
- the diagnostic provider state is not labelled diagnostic-only, or the runtime
  query was not blocked by the expired key, or the runtime claims to have
  observed EXECUTED while staying in reconciliation;
- a query-unavailable case records no applied effect, retries blindly, or omits
  the query failure evidence;
- a lost response duplicated or lost the effect;
- a live run lacks plan digest, approval id/digest, or its approval binding
  does not match the run's run/plan/spec digests;
- a task has no transition history, no effect key, no provider evidence, or no
  effect transitions;
- a verification reference is missing or its file does not exist.

Seventeen tests in `tests/test_week4_v6_capstone.py` prove each of those rules,
including that the committed artifact satisfies the same checks that produced it.

## Reproducing

    python scripts/week4_v6_capstone.py              # full: 3 live + controlled
    python scripts/week4_v6_capstone.py --reuse-live # controlled only, no spend

A pre-live smoke test exercises trace extraction on a controlled run, so a
harness defect cannot consume API budget again.

## Harness lesson: --reuse-live is enforced, not intended

The live tier once re-ran during an audit because reuse was only an operator
choice. `run_live()` now raises if `--reuse-live` is on the command line, and
`reuse_live()` raises if a recorded live scenario is missing instead of falling
back to spending. Both are covered by tests, so accidental live execution fails
loudly before any API call.

## Honest limits

1. Plan shape is model-chosen (5, 6 and 4 tasks across runs); the check is one
   effect per executed task, not a fixed task count.
2. One model, three runs. No reliability claim.
3. Providers are local SQLite adapters; no real external system is contacted.
4. Identity is the local fixture authenticator; production identity NOT TESTED.
5. Crash injection is at node boundaries; mid-task recovery is delegated to the
   V3 matrix, not re-executed here.
6. `approval_replay` proves cross-run rejection. Same-run idempotent replay is
   covered by `test_replayed_run_does_not_duplicate_effects`.

## Gate

Overall PASS on 11/11 mandatory scenarios, derived by `evaluate()`.
