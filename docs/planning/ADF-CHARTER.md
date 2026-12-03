# ADF charter — problem, goal, drift, acceptance (consolidated 2026-12-01)

This document is the single consolidated statement of what ADF is for, what is
actually built, where the programme has drifted, and what measurable acceptance
means. It supersedes scattered session notes as the reference for "are we done".

## 1. Problem statement

Enterprises want to delegate real digital work to autonomous agents, but cannot
safely do so today because:

1. **Output is confused with outcome.** An agent can produce a plan, a diff or a
   report without producing a verified business result. Success is self-declared.
2. **Autonomy has no authority boundary.** Agents can act beyond their mandate,
   replay approvals, duplicate external effects, or spend without a budget.
3. **Evidence is not independent.** The producer grades its own work; captured
   output is mutable; stale evidence is presented as current.
4. **Multi-tenant and economic operations are unsafe.** Shared memory, shared
   checkpoints and shared cost pools leak across tenants; reputation and pricing
   can be gamed.
5. **Operations are not production-grade.** No identity, no deployment gate, no
   measured SLO, no external audit anchor, no recovery proof.

ADF's problem is to build the control system that makes delegated digital work
provable: intent in, verified outcome out, with bounded authority, independent
verification, tenant isolation, audit and cost accounting.

Mission (CLAUDE.md): "ADF transforms business intent into verified, deployable
digital outcomes through controlled, evidence-driven engineering workflows."

## 2. Original goal and scope

Source: the Production-Grade ADF series (W1-W12, 84 sessions) plus bonus W13.
The plan's own definition: "Fully implemented = all 12 weeks' Final Acceptance
Gates + W13 release criteria."

| Week | Intended capability |
|---|---|
| W1 | Engineering foundation: typed models, task state machine, acceptance gate |
| W2 | Mathematical planning: requirements, DAG/CPM, plan validation |
| W3 | Claude Code engineering harness: rules, skills, subagents, hooks, MCP |
| W4 | LangGraph control plane: authorisation, effects, evidence lifecycle |
| W5 | Production reliability and governance: SLOs, security, tenant cost, release, audit |
| W6 | Autonomous evaluation and learning: evaluation contract, ADF-50, memory, strategy |
| W7 | Multi-project, multi-tenant factory: isolation, scheduling, locks, recovery |
| W8 | Universal digital asset factory: ontology, contracts, registry, graph, verification |
| W9 | Business outcome engineering: outcome contracts, measurement, attribution |
| W10 | Autonomous business operations: matching, transactions, approvals, saga, invoice-to-pay |
| W11 | Verified business network: capabilities, trust, negotiation, commerce, settlement |
| W12 | Autonomous economy optimisation: state, matching, reputation, causal, twin |
| W13 | Bonus CEC: constitution, ontology, analyzer, evidence engine, hooks, controller |

Non-goals: a general-purpose chatbot, a model-training project, a replacement for
human financial authority, or a claim of production readiness without external
evidence.

## 3. Are we solving the correct problem?

**Yes at the mission and architecture level; no at the proof level.**

Aligned:
- plan/execution separation, controller-owned state, independent verifier;
- evidence-gated acceptance, tamper detection, stale-evidence rejection;
- bounded authority: approvals, budgets, tenant checks, release gates;
- audit, outcome contracts, cost accounting, recovery;
- no unrelated scope; ADF and AAO remain separate.

Drift that must be named:

| Drift | What happened | Correction |
|---|---|---|
| Metric substitution | 61/61 session gates and 1,483 tests became the visible target; production approval is still false | Make outcome-level and production ACs primary; sessions are evidence, not the goal |
| Simulation substitution | W8-W12 business/network/economy run against fake ERP, synthetic network, synthetic twin, greedy optimiser | Integrate one real ERP sandbox, one real network participant, measure the gap |
| Scope addition before closure | W13 CEC (out-of-syllabus) and the Claude Code proof expanded after W12 while production gates stayed open | Treat W13 as bonus; production gates take priority now |
| Documentation drift | README described Week 1; the authoritative plan still said W8-W13 "NOT STARTED" until today | Both corrected; plan status now reflects 2026-12-01 |
| Evidence-class drift | Many PASSes are in-process/structural, not production measurements | Label evidence class on every claim; do not promote synthetic results |

The programme has built a **verified prototype of a digital factory**, not yet a
**digital factory operating real business transactions**. That is the honest
distance. It is a proof-of-control success and a production-certification gap,
not a wrong direction.

## 4. Expected final output

ADF is done when it is a deployable service plus a certification pack, not a
repository of passing tests:

1. **Runtime**: API/CLI, planner, controller, worker runtime, PostgreSQL, object
   storage, OIDC identity, observability, queue/orchestrator.
2. **Verified business workflow**: at least invoice-to-pay against a real ERP
   sandbox, with approval, posting, reconciliation and measured cycle-time KPI.
3. **Production controls**: signed artifacts, staging deploy, canary, executed
   rollback, SLOs, alerting, runbooks, DR.
4. **Trust**: audit hash chain, provider receipts, external anchor, independent
   assessment.
5. **Evidence pack**: reproducible acceptance report, ADF-50 result with baseline,
   fault matrix, cost accounting, known limitations.
6. **Operator surface**: someone other than the builder can run it from docs.

"Done" is `approved_for_production: true` and `deployment_allowed: true` backed
by external evidence — not a gate count.

## 5. Success factors

1. **Outcome, not output**: the business KPI moves and is measured independently.
2. **Bounded autonomy**: zero unauthorised external effects; approvals, budgets,
   scopes and tenant boundaries enforced before action.
3. **Independent verification**: the producer never grades its own work.
4. **Isolation everywhere**: database, checkpoints, memory, evidence and cost.
5. **Operability**: deploys, rolls back, recovers, alerts and meets SLOs.
6. **Auditability**: every effect traceable to authority and evidence; tamper and
   replay detectable.
7. **Cost discipline**: cost per accepted outcome is known and inside target.
8. **Usability/adoption**: an operator can run the workflow without reading tests.
9. **Honesty**: unmeasured claims are NOT_VERIFIED; no synthetic result promoted.

## 6. Measurable acceptance criteria (system level)

These replace "all sessions pass" as the definition of success. Current status is
measured on the tree recorded in `evidence/plan/status.json` (runner 2.0); the
evidence record carries its own commit, so no hard-coded SHA goes stale. Verify
with `scripts/adf_plan_gate_runner.py --verify-all --strict-commit` at the pinned
commit.

| ID | Criterion | Target | Current | Evidence |
|---|---|---|---|---|
| SAC-1 | Session coverage (post-baseline) | 61/61 gated sessions PASS (W6-W13); W1-W5 are pre-gate, see SESSION-RECONCILIATION.md | MET for 61; W1-W5 not session-gated | evidence/plan/status.json |
| SAC-2 | Deterministic E2E | 8/8 stages, every stage asserts | MET | evidence/e2e/local.json |
| SAC-3 | Live process/service E2E | 8/8 including verifier CLI, MCP call, PG RLS, OTLP, canary | MET (local) | evidence/e2e/live-e2e.json |
| SAC-4 | Safety invariants | 0 cross-tenant reads/writes, 0 duplicate postings, 0 postings without valid approval, replay rejected | MET in adversarial suite | pytest -k negative, tests/e2e |
| SAC-5 | Evidence integrity | 100% of claims bound to evidence; tamper and stale detected | MET locally | tests/plan/test_w13_l4.py, audit tests |
| SAC-6 | Agent execution | 1 approved task implemented by Claude Code and accepted by CEC; ADF-50 n=50 executed | MET (46/50 first pass, 4 retried 4/4) | docs/planning/CLAUDE-CODE-PROOF.md |
| SAC-7 | Real business transaction | 1 invoice posted and reconciled in a real ERP sandbox, no duplicates | NOT MET (fake ERP) | W10 completion limits |
| SAC-8 | Production identity | OIDC/enterprise directory, service identities, two-person release | NOT MET | W5 assessment item 1 |
| SAC-9 | Deployment | staging deploy, canary, executed rollback from the pipeline | NOT MET (process-level rehearsal only) | GAP-CLOSURE.md |
| SAC-10 | Production SLO | p95/error budget measured under staging load over a defined window | NOT MET (local load only) | GAP-CLOSURE.md |
| SAC-11 | External anchor | audit head notarised externally and verified | NOT MET (CF-05) | GAP-CLOSURE.md |
| SAC-12 | Isolation at all shared boundaries | DB, checkpoint store, memory, evidence and network service | PARTIAL (DB/checkpoint/memory yes; network service no) | tests/plan/test_gap_w7_g4_g5.py |
| SAC-13 | Recovery | crash resume with 0 duplicate external effects | MET at factory level | tests/plan/test_gap_w7_g14.py |
| SAC-14 | Cost per accepted outcome | known and <= agreed target | UNKNOWN (ADF-50 plan cost $2.99/50; no business baseline) | evidence/claude-code/adf50-live.json |
| SAC-15 | Independent production assessment | external reviewer signs the evidence pack | NOT DONE | — |

SAC-1..6 and 13 are engineering acceptance. SAC-7..12, 14 and 15 are production
certification. The programme has passed the first group and not the second.

## 7. What is actually implemented

Repository scale: 190 commits, 991 tracked files, 29 packages, 208 source files,
20,590 source LOC, 73 test files, 5,809 test LOC, 61 session evidence records.
Full suite 1,483 passed with live services; CI green.

Implemented and verified:
- **Foundation (W1-W4, pre-existing)**: typed models, task state machine,
  acceptance gate, planning DAG/CPM, verifier, authorisation, effects, evidence
  lifecycle, LangGraph control plane, MCP read-only server, Claude Code harness.
- **W6**: evaluation contract, ADF-50 corpus and scorecard, memory promotion,
  strategy learning, controlled improvement, real HipCortex HTTP adapter and live
  round-trip.
- **W7**: tenant/project model, live PostgreSQL RLS, worktrees, quota scheduler,
  fencing locks, cost attribution, failure isolation, crash-resumable rounds,
  cross-project impact graph, service-level memory isolation.
- **W8**: asset ontology, typed contracts, registry, operations, versioned graph,
  independent verification and release manifests.
- **W9**: outcome contracts, KPI ontology, measurement, event ledger,
  attribution, reconciliation, outcome report.
- **W10**: business ontology, capability registry/MCP contracts, three-way
  matching with Decimal, transaction state machine, version-bound single-use
  approval, saga/outbox, invoice-to-pay flow, business evidence graph.
- **W11**: network invariants, capability graph, trust/credentials, negotiation,
  commerce gateway, reputation/dispute/settlement, logistics capstone.
- **W12**: network state, constrained assignment, robust reputation, causal
  evaluation, digital twin, champion/challenger, 12-week strategy capstone.
- **W13**: CEC constitution, 16-mode failure ontology, AST analyzer, evidence
  engine, hooks, workflow, controller, recovery, LangGraph boundary, security
  scan, token efficiency, 50-task release gate.
- **Ops/E2E additions**: SBOM and artifact provenance, process-level canary and
  rollback, OTLP/HTTP export, SLO load gate, end-to-end business/control pipeline,
  live gate across verifier/MCP/plan runner/PostgreSQL/OTLP/canary, CI E2E step.
- **Live agent proof**: Claude Code implemented CLAUDE-EXEC-1 end to end under
  hooks; the CEC controller drove a live session to ACCEPT/VERIFIED; ADF-50 ran
  as 50 live sessions; Anthropic claude-sonnet-4-5 exercised on a subset.

Simulated or partial (explicitly not production):
- fake ERP, no SAP/Oracle connector; no currency/tax engine;
- synthetic network, market and digital twin; greedy optimiser, not MILP;
- production identity, deployment, SLO, external notarisation absent;
- memory isolation is service-level in-process, not a distributed service;
- multi-model reliability not measured beyond a 3-task Anthropic subset;
- W5 production gaps (8 items) remain open; production approval false.

## 8. What the next phase must be

1. Stop adding syllabus modules. The 13 weeks are implemented; more modules do
   not move production acceptance.
2. Close SAC-8/9/10 in one staging environment: OIDC, deploy, canary, rollback,
   SLO window.
3. Integrate one real ERP sandbox (SAC-7) and measure the business KPI.
4. Close CF-05 with an external anchor (SAC-11) when the trust track is reopened
   with explicit authorisation.
5. Measure SAC-14 and obtain an independent assessment (SAC-15).
6. Keep the parked B-EXT-1..5 track parked until the user reopens it; Bootstrap
   Apply remains unauthorised.

The correct problem is still in front of us. The engineering control system is
built and proven locally; the production proof is not.
