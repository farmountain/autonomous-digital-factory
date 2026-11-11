# W4-V4 — Executor state machine + authenticated authorization

Date: 2026-11-11
Code: `src/adf/control/{task_state,identity,revocation,authorization,graph,ledger}.py`
Evidence: `evidence/week4/v4/{transition-trace,approval-and-negative-cases}.json`

## Workstream A — TaskExecution is the executor

The executor no longer derives statuses. Per task it:

    load persisted state -> TaskExecution.move() -> persist state + append transition
    -> project TaskResult from the persisted state

Transition trace from a real run (`transition-trace.json`, 12 rows, 4 tasks):

    PLANNED -> STARTED -> EFFECT_CONFIRMED -> VERIFIED   (each task)

Recovery paths use the same API:

    PLANNED -> STARTED -> OUTCOME_UNKNOWN -> RECONCILIATION_REQUIRED -> EFFECT_CONFIRMED

Sink evidence for a task with no local start is treated as STARTED (never as
success). Illegal moves raise and the run fails closed. `final_verify_node`
refuses DONE unless every task's persisted state is VERIFIED — missing state and
STARTED both fail with an explicit error.

Workstream A acceptance:

| ID | Result |
|---|---|
| AC-V4-01 executor uses TaskExecution | PASS (`test_every_task_follows_the_state_machine`) |
| AC-V4-02 TaskResult is a projection | PASS (`projection agrees: True`, 4/4) |
| AC-V4-03 illegal transitions fail closed | PASS (unit + final_verify refusal) |
| AC-V4-04 transition evidence attributable | run, task, plan, seq, attempt, key, sink ref, reason, time |
| AC-V4-05 crash recovery without duplicates | PASS (V3 matrix re-run, 8/8) |
| AC-V4-06 multi-step resumes at first incomplete step | PASS |
| AC-V4-07 recovery interruptible/repeatable | PASS |

## Workstream B — Authenticated approval

Four contracts:

    Authenticator   verifies identity evidence -> Principal
    ApprovalPolicy  decides whether that principal may approve this scope
    RevocationStore fail-closed revocation lookup
    authorize()     binding + expiry + decision + revocation

ApprovalEvidence binds: approval_id, run_id, plan_digest, specification_digest,
approver_subject, authentication_context, approval_scope, policy_version,
issued_at, expires_at, decision, issuer.

Negative cases (`approval-and-negative-cases.json`), all refused:

| Case | Reason |
|---|---|
| no evidence | ACCEPTED does not authorize execution |
| tampered principal | signature does not verify |
| wrong run / plan / specification | binding mismatch |
| wrong scope | policy denies scope |
| stale policy version | policy version mismatch |
| expired | approval has expired |
| decision DENIED | not APPROVED |
| rejected phase | plan is not verified |
| revoked | approval revoked |
| revocation store unavailable | fails closed |

A subject string is not authentication: an unsigned or re-signed subject fails.
A changed plan, spec, scope or policy version invalidates the approval, so one
plan's approval cannot authorize another.

Workstream B acceptance:

| ID | Result |
|---|---|
| AC-V4-08 evidence binds run/plan/spec/principal/scope/policy | PASS |
| AC-V4-09 authentication ≠ authorization | PASS (separate contracts) |
| AC-V4-10 expiry and revocation enforced | PASS |
| AC-V4-11 cross-run/plan/scope replay rejected | PASS |
| AC-V4-12 plan revision invalidates approval | PASS (digest binding) |
| AC-V4-13 no effect before authorization | PASS (ledger 0 on refusal) |
| AC-V4-14 unavailable evidence fails closed | PASS |

## Regression

AC-V4-15..22: verifier untouched (V1 tests), live planner (V2 tests), crash matrix
re-run 8/8 (V3), Week 2 semantics unchanged, guard 0b41356, EXP-PLAN-005 d319e61,
full suite/container/Ruff/CI green.

## Identity mode — read this before claiming production auth

    identity_mode = "local-test-fixture" when ADF_TEST_IDENTITY=1

`LocalTestAuthenticator` is an HMAC fixture. It is **not** OIDC/JWT, not an
enterprise directory, and not proof of a real human. Without the env flag the
control plane has no authenticator and refuses every authorization with
"Authorization is not configured". Production identity integration is
**NOT TESTED**; the adapter seam (`Authenticator` protocol) is the integration
point.

## Honest limits

1. Test fixture identity, not production authentication.
2. Revocation is a local SQLite table; a real system needs a distributed,
   authenticated revocation source and defined availability semantics.
3. Transition history is append-only by convention in SQLite, not tamper-evident
   against someone with write access to the file.
4. Crash injection remains named-point, not arbitrary-instruction.
5. No external effects; controlled sink only.

## Gate

473 tests, 100% statement (1638) and branch (378) coverage, Ruff clean,
container 473 passed, CI green.
