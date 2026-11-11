# ADF-ADR-025: Evaluation and Benchmark Integrity

## Status
Accepted (Week 6, Session 6).

## Context
An evaluator that can invent success, drop hard cases or let the executor verify
its own work turns learning into error amplification. Week 6 requires the
evaluator to be independent, reproducible and honest about missing evidence.

## Decision
1. Evidence is read-only and digest-bound; the reader rejects missing required
   fields and malformed JSON rather than inferring them.
2. Missing verification → INCONCLUSIVE; missing cost stays `None`, never zero;
   unknown failure classes are preserved as observed.
3. Security, authorization and security-relevant failure classes are hard gates:
   they force FAILED regardless of acceptance rate.
4. Regression uses a fixed denominator: fewer eligible cases, hidden failures,
   omitted interventions or INCONCLUSIVE-as-PASS all block a candidate.
5. Benchmark integrity checks compare dataset and criteria digests, evaluator
   version and identity; the executor may not be the final evaluator.
6. Small samples are labelled exploratory; no significance claim is made.

## Alternatives
- Weighted scores with thresholds — rejected: a security regression can be
  averaged away.
- Trusting the candidate's own reported metrics — rejected: that is the attack.
- Treating cost absence as zero — rejected: it fabricates an improvement.

## Consequences
- A candidate can be better on average and still rejected.
- Evaluation results are versioned (`evaluator_version`, schema, evidence digest)
  and stored insert-only, so re-evaluation is idempotent.
- No multi-tenant claim: the store is a single-tenant experimental boundary.

## Security impact
Deterministic verdicts, retained failures and digest binding remove the obvious
reward-hacking paths; provenance and approval binding prevent silent substitution.

## Tests
tests/test_evaluation_engine.py, tests/test_regression.py,
tests/test_reward_hacking.py
