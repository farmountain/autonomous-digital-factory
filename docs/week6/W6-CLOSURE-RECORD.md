# Week 6 — Programme Closure Decision

Status: frozen · commit a68dda27 (prior S9 work) · supersedes session records for
programme-level wording.

## Delivered capability

Week 6 established a controlled-improvement engine with a reported implementation
path for:

1. Evidence-grounded evaluation.
2. Falsifiable improvement hypotheses.
3. Versioned and digest-bound candidates.
4. Bounded offline experiments.
5. Fixed-denominator regression evaluation.
6. Benchmark and evaluator integrity checks.
7. Digest-bound approval records.
8. Separation of proposal, evaluation, authorization and execution.

The system does not authorize production deployment through this workflow.
`deployment_allowed` remains false.

## Assurance limitations

- Wall-clock experiment enforcement is incomplete.
- Reviewer identity is represented by a fixture, not authenticated identity.
- Regression evidence is limited to pilot experiments.
- Cost estimates are not reconciled against billing.
- Cross-task generalization has not been demonstrated.
- G11 Regression Gate: PARTIAL.
- G12 Controlled Improvement: PARTIAL.

## Separate capability: empirically validated autonomous learning

This capability is **NOT DEMONSTRATED**.

Only one task specification has genuine planner-execution evidence. Repeated runs
provide limited repeatability evidence, not cross-task generalization.

The S8 candidate result is directional and exploratory, not proof of improvement
or grounds for baseline replacement.

## Final programme decision

Week 6 is recorded as:

- **Controlled-improvement engine — PARTIAL.**
- **Empirically validated autonomous learning — NOT DEMONSTRATED.**

No production self-improvement, automatic candidate adoption or autonomous policy
modification is authorized.

Any subsequent evidence-acquisition programme requires a separate scope and
explicit authorization.

## Evidence-class invariants (unaffected by closure)

Historical execution · controlled benchmark · synthetic evaluator-test · live
experimental evidence must never be silently mixed. A synthetic case tests the
evaluator; it cannot establish generalization. Valid run = clean DAG + plan-issue
validation; accepted_tasks = tasks of VALID runs only; the absolute adoption gate
(any candidate INVALID blocks) is separate from relative regression; estimated cost
is never reported as reconciled billing.
