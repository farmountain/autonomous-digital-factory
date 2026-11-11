# ADF Production Readiness v0.1 — Week 5 assessment

Status: **engineering milestone accepted; production approval withheld**
Generated from: `docs/production-readiness/assessment.json`
Baseline: Week 4 closed at `052cd1a`; Week 5 executed on top of `2fd35f7`.
Source commit and CI for this assessment are recorded in the final Week 5 report.

## What was built

| Day | Deliverable | Evidence |
|---|---|---|
| D1 | SLIs/SLOs, error budgets, health, recovery metrics | `docs/evidence/59-week5-day1-sre.md` |
| D2 | Tracing, propagation, metrics, redaction | `docs/evidence/60-week5-day2-observability.md` |
| D3 | STRIDE, tool guard, egress, secrets, policy | `docs/evidence/61-week5-day3-security.md` |
| D4 | Tenant isolation, atomic budgets | `docs/evidence/62-week5-day4-tenant-cost.md` |
| D5 | Release gate, artifact identity, canary, rollback | `docs/evidence/63-week5-day5-deployment.md` |
| D6 | Hash-chained audit, incidents, runbooks | `docs/evidence/64-week5-day6-audit-incident.md` |
| D7 | 12 fault injections, derived assessment | `evidence/week5/capstone/F01..F12.json` |

## Fault injections

| ID | Fault | Verdict |
|---|---|---|
| F01 | LLM timeout | PASS — bounded retries, then escalation |
| F02 | MCP unavailable | PASS — breaker opens, blocks, one half-open trial |
| F03 | Worker crash | PASS — durable state resumes legally |
| F04 | Duplicate execution | PASS — one external effect |
| F05 | Prompt injection | PASS — tool boundary denies every claim |
| F06 | Secret exposure | PASS — blocked and redacted |
| F07 | Cross-tenant access | PASS — no read at the data boundary |
| F08 | Budget exhaustion | PASS — refuses before overspend |
| F09 | Evidence tampering | PASS — hash mismatch detected |
| F10 | Release failure | PASS — gate denies with reasons |
| F11 | Infinite replanning | PASS — iteration cap escalates |
| F12 | Database unavailable | PASS — readiness false, no fabricated state |

## Gates

| Gate | Status | Support |
|---|---|---|
| G1 Reliability | PASS | SLO tests, budgets, breaker |
| G2 Observability | PASS | committed trace + metrics snapshot |
| G3 Security | PASS | role matrix, threat model |
| G4 Prompt injection | PASS | adversarial corpus |
| G5 Secrets | PASS | scanner + redaction tests |
| G6 Tenant isolation | PASS (SQLite); RLS NOT TESTED live | isolation tests + RLS contract |
| G7 Cost governance | PASS | atomic budget tests |
| G8 Audit | PASS | chain + coverage |
| G9 Evidence integrity | PASS | tamper detection |
| G10 Deployment | PASS | release gate tests |
| G11 Rollback | PASS | rollback policy tests |
| G12 Incident response | PASS | three tabletop records |

## Production approval: FALSE

`approved_for_production` is false. A local capstone does not establish:

1. production identity (OIDC/enterprise directory) — NOT TESTED;
2. a real external provider or real deployment — NOT TESTED;
3. PostgreSQL RLS against a live server — SQL checked statically only;
4. canary and rollback as executed operations — policy checks only;
5. SLOs measured under production load — definitions only;
6. multi-tenant isolation of LangGraph checkpoints — not implemented;
7. external notarisation of the audit chain — hashing only;
8. multi-model reliability — not measured.

The engineering milestone is accepted because every fault has an individual,
committed result and the gate verdicts are derived from those results, not typed
by hand. That is a different claim from production certification, and the
assessment keeps them separate.

## Reproducing

    python scripts/week5_capstone.py     # writes F01..F12 and assessment.json
    pytest -q                            # full suite
    docker compose run --rm adf-verifier # container suite
