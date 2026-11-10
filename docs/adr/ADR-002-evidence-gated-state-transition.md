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

## Why Evidence instead of a status flag

A boolean such as `passed = true`, or a status string set by the producer, is a
claim with no attributes. It cannot answer which subject it refers to, who
observed it, when, under which execution, or what the underlying report was.
It also cannot be extended later: adding provenance to a boolean means changing
every caller.

Evidence is a record with a subject, a type, an observed result, an executor,
an observation timestamp and an optional report location plus integrity hash.
The acceptance gate consumes that record today and the same interface can carry
signed, re-executed evidence later without changing the gate's contract.

## Decision

1. `Task` is frozen (`ConfigDict(frozen=True)`); status cannot be assigned.
2. All status changes go through `adf.core.state_machine.transition_task`.
3. Transitions are a closed whitelist (`ALLOWED_TRANSITIONS`, 11 edges).
4. `VERIFYING -> ACCEPTED` requires at least one `Evidence` whose
   `subject_id == task.id` and whose `result == PASS`.
5. `EXECUTING|VERIFYING -> FAILED` requires a non-blank failure reason.
6. Retries are bounded: `can_retry()` admits only counters in `[0, 3)`.
7. `Task` rejects construction in `ACCEPTED` (`model_validator`), closing the
   path where `Task(status=ACCEPTED)` fabricated acceptance without evidence.
   Persisted rows load only through `Task.rehydrate()`, which re-validates every
   field but is a *trusted* path: a forged row still loads. That residual is the
   provenance work below, not something a schema guard can settle.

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

## Validation

Each rule in this ADR is enforced by executable checks, not by the prose above:

| Rule | Enforced by |
|---|---|
| Task state is not writable | `tests/test_task.py::test_task_cannot_be_mutated` |
| ACCEPTED is not constructible | `tests/test_task.py::test_constructed_accepted_task_is_rejected`, `::test_acceptance_bypass_via_revalidation_is_rejected` |
| Persisted accepted rows still load | `tests/test_task.py::test_accepted_task_rehydrates_from_persisted_json`, `::test_rehydrate_rejects_short_title` |
| Closed transition whitelist (11 edges) | `tests/test_state_machine.py::test_transition_table_matches_documented_flow`, `::test_unknown_target_state_is_rejected` |
| `ACCEPTED` requires passing, subject-bound evidence | `tests/test_state_machine.py::test_verifying_without_evidence_is_rejected`, `::test_acceptance_rejects_wrong_subject_evidence`, `::test_acceptance_rejects_failing_evidence` |
| `FAILED` requires a non-blank reason | `tests/test_state_machine.py::test_failure_requires_reason`, `::test_failure_rejects_blank_reason` |
| Retries are bounded | `tests/test_adversarial.py::test_experiment_e_retry_limit`, `::test_experiment_e_negative_retry_count_is_rejected` |
| Forged evidence is a known, asserted gap | `tests/test_adversarial.py::test_experiment_b_forged_evidence_is_a_known_limitation` |

`scripts/verify_adrs.py` re-checks these mappings (including that every cited
test still exists) so this ADR cannot drift away from the code.
