# ADF-ADR-024: Controlled Self-Improvement

## Status
Accepted (Week 6, Session 6) — offline only, no production promotion.

## Context
ADF can evaluate completed runs and could propose changes to itself. Without a
lifecycle that separates proposal, experiment, evaluation, approval and
deployment, a candidate could approve itself, and a benchmark pass could be
mistaken for permission to deploy.

## Decision
1. A 14-state lifecycle (OBSERVED … APPROVED/REJECTED/HELD/ABORTED) with an
   explicit transition table; production deployment is not a state.
2. Hypotheses must be falsifiable: baseline metric, expected direction, minimum
   effect size, cost ceiling, falsification conditions. Changing a threshold
   creates a new hypothesis version.
3. Candidates are digest-bound and refused if they name a protected control
   (security policy, authorization, release gate, verification acceptance,
   budget ceiling, tenant isolation, audit configuration, evaluator permission).
4. Experiments are offline, budget-bounded (runs, seconds, cost), refuse
   production tools, and record every run including failures, timeouts and aborts.
5. Approval is an evidence-bound record (candidate digest, experiment,
   evaluation, baseline, benchmark and evaluator versions, reviewer identity and
   scope). Creators cannot approve their own candidates; approval never deploys.

## Alternatives
- Trust the candidate after a benchmark pass — rejected: measurement is not
  authorization.
- Allow the agent to edit thresholds after seeing results — rejected: that is
  reward hacking with extra steps.
- Reuse the Week 4 approval object unchanged — rejected: it binds plan digests,
  not candidates, benchmarks and evaluators.

## Consequences
- Every promotion requires a human or policy-service record naming exact digests.
- A candidate changed after approval is automatically invalid.
- The lifecycle can stall (HELD) but cannot skip from EXPERIMENT_RUNNING to
  APPROVED.

## Security impact
Protected-control modification is rejected at candidate construction. The
workflow has no deployment function; `deployment_allowed` is always false.

## Tests
tests/test_learning_lifecycle.py, tests/test_learning_edges.py
