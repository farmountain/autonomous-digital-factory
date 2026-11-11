# Week 6 charter — Autonomous Evaluation & Learning Engine

Baseline: `80ecb98` (Week 5 accepted with exceptions). Production approval: FALSE.

## Principle

Intelligence proposes. Evaluation measures. Independent verification challenges.
Policy authorizes. Runtime executes. Evidence verifies. ADF accepts or rejects.

Memory is learning material, not authority. Historical success is not proof of
future correctness.

## Permitted

1. Evaluation of completed ADF workflows (quality, cost, failure patterns).
2. Episodic, semantic and procedural memory prototypes in isolated storage.
3. HipCortex integration experiments in an isolated single-tenant environment.
4. Learning recommendations with measurable acceptance criteria.
5. Controlled offline evaluation of proposed improvements.

## Prohibited until the matching control is tested

- Shared multi-tenant memory and cross-tenant retrieval (blocks on CF-01).
- Automatic modification of production policy, permissions or release gates.
- Learning-driven execution without independent authorization.
- Production deployment based only on simulated canary/rollback evidence.

## Acceptance shape for Week 6

Every learning artefact must carry: the evaluation window, the baseline it is
compared against, the metric and its definition, the sample size, and an explicit
NOT TESTED where the evidence is insufficient. A recommendation that cannot be
measured is recorded as a hypothesis, not as an improvement.
