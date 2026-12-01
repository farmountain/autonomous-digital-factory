# ADF gate ledger — syllabus gate IDs

Session PASS is not the same as syllabus gate PASS. The runner proves a
session's acceptance commands; this ledger records the syllabus gate status and
every gate that is still open. Update it when a gate closes.

## W6 — Evaluation & Learning

| Gate | Status | Note |
|---|---|---|
| G1 Evaluation Contract | PASS | contract_id binds dataset+evaluator versions |
| G2 Benchmark | PASS (corpus) | 50 tasks defined; live results NOT MEASURED |
| G3 Scoring | PASS | hard gate overrides composite score |
| G4 Statistical Reporting | PASS | n + Wilson interval |
| G5 Episodic | PASS | evidence refs required |
| G6 Semantic | PASS | source + scope required |
| G7 Procedural | PASS | preconditions + verification required |
| G8 Promotion | PASS | verified evidence in scope only |
| G9 HipCortex Adapter | PARTIAL — OPEN | local contract only; real HipCortex NOT TESTED |
| G10 Strategy Learning | PASS (offline) | qualified outcomes only; live performance NOT MEASURED |
| G11 Regression Gate | PASS | silent capability loss blocked |
| G12 Controlled Improvement | PASS | provenance-bound approval; deployment false |

## W7 — Multi-Project & Multi-Tenant Factory

| Gate | Status | Note |
|---|---|---|
| G1 Tenant Registry | PASS | |
| G2 Identity | PASS | |
| G3 RLS | PASS | live PostgreSQL |
| G4 Memory Isolation | PASS (store) — service NOT TESTED | |
| G5 Evidence Isolation | PASS (artifacts) — evidence store NOT TESTED | |
| G6 Workspace | PASS | |
| G7 Scheduler | PASS | in-process |
| G8 Quota | PASS | |
| G9 Fairness | PASS | in-process |
| G10 Concurrency | PASS (model) | not a distributed lock service |
| G11 Failure Isolation | PASS | |
| G12 Cost Attribution | PASS (estimated) — billing NOT TESTED | |
| G13 Cross-Project Dependency | OPEN — NOT TESTED | deferred to W8 asset graph |
| G14 Recovery | OPEN — NOT TESTED | factory worker-crash recovery missing |

## W8 — Universal Digital Asset Factory

| Gate | Status | Note |
|---|---|---|
| G1 Ontology | PASS | |
| G2 Contract | PASS | JSON Schema + compatibility |
| G3 Registry | PASS | |
| G4 Operations | PASS | |
| G5 Graph / Composition | PASS | in-process |
| G6 Verification / Provenance | PASS | generator != verifier |

## W9 — Business Outcome Engineering

| Gate | Status | Note |
|---|---|---|
| G1 Outcome chain | PASS | |
| G2 KPI ontology | PASS | |
| G3 Measurement | PASS | |
| G4 Event ledger | PASS | |
| G5 Attribution | PASS | conditional causal claims |
| G6 Financial reconciliation | PASS | synthetic pilot data |

## W10 — Autonomous Business Operations

| Gate | Status | Note |
|---|---|---|
| G1-G15 | PASS | see W10-COMPLETION.md |
| G16 Business evidence graph | OPEN — PARTIAL | refs returned; no graph assembly |

## W11 — Verified Business Network

| Gate | Status | Note |
|---|---|---|
| G1 Discovery | PASS | |
| G2 Identity & trust | PASS | |
| G3 Authorization | PASS | |
| G4 Commerce | PASS | |
| G5 Verification | PASS | |
| G6 Settlement | PASS | in-process only |

## W12 — Autonomous Economy Optimization

| Gate | Status | Note |
|---|---|---|
| G1-G12 | PASS (model) | see W12-COMPLETION.md; greedy optimizer, synthetic twin |

## W13 — Bonus CEC

| Gate | Status | Note |
|---|---|---|
| G0-G8 | PASS | see W13-COMPLETION.md; static/in-process |

## Standing open items

Closed 2026-12-01 with live evidence (see GAP-CLOSURE.md): W6-G9, W7-G4, W7-G5,
W7-G13, W7-G14, W10-G16, CF-01, CF-02 (process level), CF-03, CF-04.

Still open:
- CF-02 container/orchestrator deployment (rootless docker cgroup denied).
- CF-04 billing-source reconciliation.
- CF-05 external anchor (no external notary/witness).
- Production identity (no IdP/OIDC/JWKS).
- Production deployment, production SLO measurement, external notarisation,
  multi-model reliability.
- B-EXT-1..5 parked; Bootstrap Apply NOT AUTHORIZED.

Live agent execution is proven separately: see CLAUDE-CODE-PROOF.md (ADF-50
46/50 first pass, 4/50 retried to 4/4; Anthropic sonnet-4-5 probe + 3/3 tasks).



