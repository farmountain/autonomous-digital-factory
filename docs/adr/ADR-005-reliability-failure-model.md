# ADF-ADR-005: Reliability Failure Model and Bounded Recovery

## Status

Proposed (Week 5, Session 1) — architecture accepted pending Session 2 wiring

## Context

Week 4 closed with a control plane that keeps unknown external outcomes unknown
and never lets a retry duplicate a business effect. Those guarantees are correct
but they were enforced inside individual call sites: the executor decides
timeouts, the graph decides routing, the ledger decides confirmation. Production
operation adds failures the reference implementation never met — dependency
outages, rate limits, partial cancellation, process death under load — and any
per-call-site policy will drift.

The question this ADR answers: where does a failure become a decision, and what
may that decision never do?

## Decision

1. One taxonomy (`adf.reliability.model.FailureClass`) classifies every failure:
   TRANSIENT, DEPENDENCY_OUTAGE, TIMEOUT, RATE_LIMITED, RESOURCE_EXHAUSTED,
   DATA_INTEGRITY, UNKNOWN_OUTCOME, PERMANENT, CANCELLED, SECURITY.
2. One decision function (`decide`) maps (failure, attempt, budget) to exactly
   one of RETRY, RECONCILE, ESCALATE, FAIL, CANCEL. Precedence is fixed and
   test-locked:
   - UNKNOWN_OUTCOME → RECONCILE, always, even with budget left;
   - CANCELLED → CANCEL;
   - SECURITY / DATA_INTEGRITY / PERMANENT → FAIL;
   - RESOURCE_EXHAUSTED → ESCALATE (never a silent retry loop);
   - retryable classes → RETRY only while attempts and deadline allow, else
     ESCALATE.
3. Retries are bounded by `RetryBudget`: attempt count, exponential delay with a
   hard cap, deterministic jitter, and a wall-clock deadline that outranks the
   attempt count. No module sleeps; the caller sleeps and only after the budget
   admits the attempt.
4. Dependencies fail closed through `CircuitBreaker`: consecutive failures open
   the circuit, one half-open trial is permitted after cooldown, a failed trial
   reopens immediately, a successful trial closes and resets.
5. Cancellation is cooperative, sticky and reasoned (`CancellationToken`);
   deadlines raise rather than wait (`Deadline`).
6. Every decision is emitted as a structured event carrying
   `run/task/attempt` correlation, with a fixed secret-key redaction set. Events
   are observability, never authorization.

## Alternatives

1. **Retry in each caller** — rejected: Week 4 showed how quickly timeout policy
   diverges between executor and graph; a second copy would repeat the V4 defect.
2. **Retry every failure up to N times** — rejected: unknown outcomes and
   security failures must not be retried at all, regardless of N.
3. **Unbounded exponential backoff** — rejected: a long outage turns into a
   thundering herd and an unbounded run; the deadline bounds the cost.
4. **A library retry decorator (tenacity et al.)** — rejected for now: the
   decision table must be inspectable and testable without monkeypatching, and
   the unknown-outcome rule has no equivalent in generic decorators.
5. **Treat cancellation as a failure** — rejected: cancelled work is not a failed
   business outcome and must not be reported as one.

## Rationale

The Week 4 invariant "a retry must not silently create a duplicate business
effect" is only enforceable if the retry decision is a single function that knows
whether the outcome is known. Centralising the decision makes the invariant
reviewable and keeps call sites from re-deriving it.

## Consequences

- Session 2 must replace ad-hoc retry logic in the executor and harness with
  `decide`, or document why a call site is exempt.
- `UNKNOWN_OUTCOME` can never be `retryable`; a reviewer can check that with one
  grep instead of reading every call site.
- The failure model is provider-agnostic; provider-specific classification is
  the adapter's job (`status_code`, `outcome_known`).
- Metrics and SLOs are declared in the Session 1 evidence document but not yet
  measured; observability here is event emission, not dashboards.

## Validation

- `tests/test_reliability_model.py` — precedence, status codes, keyword
  classification, unknown-outcome rule.
- `tests/test_reliability_backoff.py` — delay growth and cap, jitter bounds,
  determinism, deadline, breaker transitions incl. a single half-open trial.
- `tests/test_reliability_events.py` — correlation shapes, recursive redaction,
  frozen events, append-only JSONL.
- 243 statements, 100% statement and branch coverage on `adf.reliability`.
