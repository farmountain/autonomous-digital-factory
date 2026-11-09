# ADR-002: Evidence-Gated State Transition

## Status

Accepted

## Context

Agents are probabilistic. Task management cannot be.

A Developer Agent can say "the code is complete and all tests pass"; that
sentence is a claim, not a verification result. If ADF accepted the claim, the
system's definition of done would be the agent's own confidence, and every
downstream artifact would inherit an unverifiable assertion.

Week 1 therefore needs a hard rule: `ACCEPTED` is reachable only through
`VERIFYING` and only with at least one passing Evidence record bound to that
specific task.

## Decision

1. `Task` is frozen (`ConfigDict(frozen=True)`); status cannot be assigned.
2. All status changes go through `adf.core.state_machine.transition_task`.
3. Transitions are a closed whitelist (`ALLOWED_TRANSITIONS`, 11 edges).
4. `VERIFYING -> ACCEPTED` requires at least one `Evidence` whose
   `subject_id == task.id` and whose `result == PASS`.
5. `EXECUTING|VERIFYING -> FAILED` requires a non-blank failure reason.
6. Retries are bounded: `can_retry()` admits only counters in `[0, 3)`.

## Why the agent's own claim is not Evidence

Evidence carries `subject_id`, `evidence_type`, `result`, `executor`,
`report_uri`, `integrity_hash` and `observed_at`. Acceptance checks the
subject binding and the result. It does **not** — this week — check who
produced the evidence, whether the executor is trusted, which commit was
tested, or whether the report was tampered with.

This is a deliberate, recorded limitation, not an oversight. Prompt-injected
or hallucinating agents can produce a structurally valid PASS record today.
`tests/test_adversarial.py::test_experiment_b_forged_evidence_is_a_known_limitation`
asserts that gap so it cannot silently disappear or be mistaken for coverage.

## Verification responsibilities that must stay separate from code generation

1. Trusted Executor Registry — only registered runners may emit accepted
   evidence.
2. Execution identity — execution id, commit SHA, test-suite version, runtime
   image digest.
3. Cryptographic signing and immutable storage of evidence.
4. Independent re-execution of the claimed test command by the gate itself.
5. Policy on which evidence types satisfy which artifact kinds.

Until those exist, "Pydantic accepted the schema" must never be reported as
"the result is verified".

## Consequences

Positive:

- An agent cannot mark its own work accepted.
- Illegal transitions fail loudly and deterministically.
- Failure is never silent (a reason is mandatory).
- Unbounded retry loops are blocked.

Negative:

- Callers must thread evidence through the transition call.
- Legitimate out-of-band fixes require an explicit recovery path
  (`FAILED -> READY`).
- Acceptance currently trusts any executor string, so the gate is necessary
  but not sufficient.

## Alternatives considered

1. Let the agent mutate `task.status` directly — rejected: no invariant can
   hold if state is writable by the producer.
2. Accept on "all tests green" boolean without a record — rejected: no
   subject binding, no audit trail, no future provenance upgrade path.
3. Require full signed evidence in Week 1 — rejected: premature; it would
   couple the data model to infrastructure that has not been designed yet.
