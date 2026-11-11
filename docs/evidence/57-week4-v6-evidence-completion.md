# W4-V6 evidence completion — every mandatory scenario, fully traced

Date: 2026-11-11
Supersedes: `evidence/week4/v6/capstone-v1.json`
  sha256 `86b04c85c2c334f09787ae45dded19c4339bf0f0e1c08c52fdbf5dd0b52779c0`
Artifact: `evidence/week4/v6/capstone.json`
  sha256 `c67a0bc7dbbbf196e576b3f3b945fed30878ad2d1535867fdff3037671ce7ee8`
Runs: `evidence/week4/v6/runs/<case>/{plan,verification,trace}.json`

## Why the live runs were re-executed

The v1 harness wrote aggregates only. It discarded the plan, approval, task and
effect identifiers — and the SQLite ledgers lived in temporary directories that
no longer exist. Traceability cannot be reconstructed from aggregates, so the
three live scenarios were re-run with durable capture. That is a harness defect,
not a new experiment: same scenarios, same model, same graph.

Additional live spend this round: $0.1528 across the three traced runs (plus
$0.0372 lost to a harness crash before trace extraction was proven).

## Scenario matrix

| Scenario | Evidence | Verdict |
|---|---|---|
| live_valid | DONE, 5 tasks, 5 effects, verifier ok, $0.0372 | PASS |
| live_repair | CYCLE + TIME_BUDGET then clean, DONE, 6 tasks, $0.0802 | PASS |
| live_crash_resume | authorized with 0 effects, resumed to DONE, 4 tasks, $0.0354 | PASS |
| approval_refusal | REFUSED, 0 effects | PASS |
| approval_replay | source DONE/4 effects; replay REFUSED ("Approval belongs to a different run"), 0 effects | PASS |
| expired_approval | REFUSED, 0 effects | PASS |
| provider_response_lost | RECONCILED, 1 effect, 1 submit | PASS |
| provider_outcome_unknown | phase OUTCOME_UNKNOWN, never DONE | PASS |
| query_unavailable | RECONCILIATION_REQUIRED, 1 submit, no blind retry | PASS |
| expired_key_after_applied_effect | RECONCILIATION_REQUIRED, 0 effects, 1 rejected submit | PASS |
| mid_task_recovery_regression | `evidence/week4/v3/crash-matrix.json`, 8/8 | PASS |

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
- an expired key is recorded as FAILED or DONE;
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
