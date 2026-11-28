# Week 7 completion record — Multi-Project & Multi-Tenant Factory

Date: 2026-11-28. Sessions W7-D1..D7 executed; each has a machine-run evidence
record in evidence/plan/sessions/W7-D*.json.

## Session → proof

| Session | Deliverable | Test |
|---|---|---|
| D1 | Organization/Tenant/Project/Workflow registry; tenant context only from a verified assertion | tests/plan/test_w7_d1.py |
| D2 | PostgreSQL RLS with FORCE + non-owner app role; cross-tenant read/write denied | tests/plan/test_w7_d2.py (live PG 17) |
| D3 | git-worktree workspaces, path containment, scope checks | tests/plan/test_w7_d3.py |
| D4 | quota scheduler with priority, fairness and global capacity | tests/plan/test_w7_d4.py |
| D5 | lease locks with expiry, heartbeat and fencing tokens | tests/plan/test_w7_d5.py |
| D6 | idempotent cost attribution + per-tenant failure isolation | tests/plan/test_w7_d6.py |
| D7 | three-tenant factory round: quotas, locks, breakers, cost | tests/plan/test_w7_d7.py |

## Gate table

| Gate | Status | Proof / gap |
|---|---|---|
| G1 Tenant registry | PASS | D1 hierarchy tests |
| G2 Identity | PASS | D1 rejects untrusted issuer, unverified signature, expired assertion and agent-supplied tenant id |
| G3 RLS | PASS | D2 live PG: same-tenant visible, cross-tenant read/update/insert denied |
| G4 Memory isolation | PASS at store level; service-level NOT TESTED | W6-D3/D4 scope filters; no shared memory service exists yet |
| G5 Evidence isolation | PASS for artifacts (RLS); evidence store NOT TESTED | D2; evidence bucket isolation remains a W5 control |
| G6 Workspace | PASS | D3 worktree paths, containment, scope |
| G7 Scheduler | PASS | D4 multi-tenant admission |
| G8 Quota | PASS | D4 quota excess rejected, never executed |
| G9 Fairness | PASS (in-process) | D4 interleaving test; no multi-node scheduler |
| G10 Concurrency | PASS (lock model) | D5 fencing/expiry; not exercised against a distributed store |
| G11 Failure isolation | PASS | D6 breaker; D7 one failing tenant does not stop others |
| G12 Cost attribution | PASS (estimated) | D6 tenant/project totals; billing reconciliation NOT TESTED |
| G13 Cross-project dependency | NOT TESTED | W7-D6 built cost/failure isolation only; asset dependency graph is W8 work |
| G14 Recovery | NOT TESTED | worker-crash recovery across the factory is not implemented |

Open gates G13 and G14 are recorded in docs/planning/GATE-LEDGER.md.

## Verification

    ADF_TEST_DATABASE_URL=... scripts/adf_plan_gate_runner.py --all
    pytest -q            # 1206 passed, 1 skipped (live-DB module without env)
    ruff check .         # clean
    ruff format --check  # clean

Runner: PASS 14 / FAIL 0 / NOT_IMPLEMENTED 47.
