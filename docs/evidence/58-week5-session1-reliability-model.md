# Week 5, Session 1 — Production reliability architecture and failure model

Date: 2026-11-11
Baseline: Week 4 closed at `052cd1a` (CI 43011363154)
New code: `src/adf/reliability/` (model, backoff, cancellation, events)
ADR: `docs/adr/ADR-005-reliability-failure-model.md`

## Scope note (read first)

The Week 5 Notion page could not be retrieved in this session: the in-app search
endpoint rejected the request and no Week 5 page appears in the workspace
navigation. This session is therefore built from the Week 5 authorization text
and its six priorities, not from a page. If the page defines different
deliverables, say so and this session will be re-scoped against it; the code
below is small enough to adjust without rework.

## What this session adds

    failure observed
        |
        v
    classify(message, outcome_known, timed_out, cancelled, status_code)
        |
        v
    decide(failure, attempt, budget) --> RETRY | RECONCILE | ESCALATE | FAIL | CANCEL
        |                                     |
        |                                     +--> RetryBudget (delay, cap, deadline)
        |                                     +--> CircuitBreaker (open/half-open)
        v
    Event(correlation=run/task/attempt, redacted) --> JsonlSink

The decision function is the only place a retry is authorised. Call sites may
not re-derive it.

## Failure matrix

| Failure class | Decision | Operator action | Week 4 invariant it protects |
|---|---|---|---|
| TRANSIENT | RETRY within budget | none unless exhausted | retries never unbounded |
| DEPENDENCY_OUTAGE | RETRY within budget, then ESCALATE | check dependency | no retry storm |
| TIMEOUT | RETRY only if the outcome is known | inspect provider | unknown outcome is not retried |
| RATE_LIMITED | RETRY behind backoff only | none | bounded cost |
| RESOURCE_EXHAUSTED | ESCALATE, never retry | add capacity | no silent loop on exhaustion |
| DATA_INTEGRITY | FAIL | reconcile data | never retry corrupt state |
| UNKNOWN_OUTCOME | RECONCILE, even with budget left | reconcile externally | unknown stays unknown |
| PERMANENT | FAIL | fix cause | no retry of deterministic errors |
| CANCELLED | CANCEL | none | cancellation is not a business failure |
| SECURITY | FAIL | security review | no retry past a denied boundary |

## Bounds

  RetryBudget      max_attempts, base/multiplier/max delay, jitter fraction,
                   deadline_s. Deadline outranks attempt count.
  Delays           nominal 0.5s, 1s, 2s ... capped at 30s; jitter ±10% by default;
                   never negative, never above the cap.
  CircuitBreaker   opens after N consecutive failures; blocks until cooldown;
                   exactly one half-open trial; failed trial reopens at once;
                   successful trial closes and resets.
  Cancellation     sticky token with reason; Deadline.check raises.
  Events           append-only JSONL, correlation run/task/attempt, fixed
                   secret-key redaction (token, password, secret, authorization,
                   api_key, private_key, authentication_context, signature).

## Declared SLO targets (NOT MEASURED)

| Target | Value | Status |
|---|---|---|
| Retry wall-clock bound per task | ≤ 120s default | declared, enforced by RetryBudget.deadline_s; not measured in a live run |
| Exponential delay cap | 30s | declared and unit-tested |
| Circuit open threshold | 3 consecutive failures | declared and unit-tested |
| Half-open trials | exactly 1 | unit-tested |
| Event write latency | does not block control flow | NOT MET — JsonlSink writes synchronously |
| Failure decision latency p95 | < 5ms | NOT MEASURED |
| Recovery success rate | to be defined | NOT MEASURED |

The last three rows are deliberately empty of claims: this session defines the
model, it does not certify production behaviour.

## Acceptance criteria

| Criterion | Evidence | Verdict |
|---|---|---|
| One taxonomy covers all failure kinds seen in W1–W4 | `FailureClass` + matrix above | PASS |
| Unknown outcome is never retryable | `test_unknown_outcome_always_wins`, `..._is_reconciled_even_when_budget_is_exhausted` | PASS |
| Cancellation outranks timeout | `test_cancellation_takes_precedence_over_timeout` | PASS |
| Security and data-integrity failures fail immediately | `test_non_retryable_classes_fail_immediately` | PASS |
| Retries bounded by attempts and deadline | `test_allows_respects_attempts_and_deadline`, `test_delay_grows_and_is_capped` | PASS |
| Backoff deterministic and jitter-bounded | `test_delay_is_deterministic_for_a_seed`, `test_jitter_stays_within_bounds...` | PASS |
| Circuit fails closed and admits one half-open trial | `test_breaker_opens_after_threshold...`, `test_half_open_allows_exactly_one_trial`, `test_half_open_failure_reopens_immediately` | PASS |
| Cancellation sticky with reason | `test_token_is_sticky_and_keeps_its_reason` | PASS |
| Events correlate run → task → attempt | `test_correlation_id_shapes`, `test_make_event_redacts_secret_fields` | PASS |
| Secrets redacted before write | `test_redact_is_recursive_and_case_insensitive` | PASS |
| 100% statement/branch coverage on the package | `pytest --cov=adf.reliability --cov-branch` | PASS (242 stmts, 84 branches) |
| Wired into the executor and graph | Session 2 | NOT DONE |
| Measured SLOs under load | later session | NOT MEASURED |

## Integration status

The model is a library, not yet the executor's policy. `EffectExecutor` still
makes its own timeout decision; that decision already matches this table
(RECONCILE for unknown), but it is not yet delegated. Session 2 replaces the call
sites and must keep the existing V5 tests green as the proof that behaviour did
not change.

## Boundaries preserved

- Guard v2.0.0 `0b41356`, EXP-PLAN-005 `d319e61`, Week 2 planning, V3 evidence:
  untouched.
- No live model calls, no external systems, no production identity.
- Week 4 invariants restated as test-locked rules, not reinterpreted.

## Honest limits

1. Classification is heuristic for messages without a status code; adapters
   should pass structured codes.
2. `JsonlSink` is synchronous; a slow disk delays the caller.
3. The breaker is per-process; no shared state across workers.
4. Cancellation is cooperative; a blocked C call will not observe it.
5. No dead-letter queue, no replay tooling, no metrics exporter yet.
6. SLO rows marked NOT MEASURED are not evidence of production readiness.
