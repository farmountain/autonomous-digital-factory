# End-to-end gate — 2026-12-01

Purpose: exercise ADF across module and process boundaries, find integration
gaps, and fix them. Production-only limits are excluded by instruction (IdP,
production deployment, external notary, production SLO traffic, B-EXT track).

## What runs

Deterministic (`scripts/adf_e2e.py`, also run by CI):

1. approval bound to the exact transaction version, with separation of duties
2. invoice flow: matching, guards, idempotent ERP posting, ERP re-read
3. duplicate posting produces one ERP record
4. business evidence graph: transaction → capability, approval, ERP, verification
5. audit hash chain over the real event values
6. outcome contract: measured effect against baseline with evidence refs
7. release gate: six components, digest-bound authorization
8. CEC verdict over the stage results

Live (`scripts/adf_live_e2e.py`, needs local services):

1. pipeline above
2. verifier as a subprocess (`python -m adf.verifier`)
3. MCP server over stdio: initialize, tools/list, tools/call
4. plan gate runner as a subprocess
5. PostgreSQL RLS: cross-tenant invisibility and idempotent usage ledger
6. OTLP span accepted by a real collector and found in its file exporter
7. canary promote, SLO load gate, rollback with the primary still serving
8. CEC verdict

Current result: all eight live stages PASS; 1483 tests pass; 61/61 plan gates.

## Gaps found and fixed

| Gap | Fix |
|---|---|
| Approval could be replayed: `verify_approval` checked `used` but the flow never consumed it | `process()` calls `consume(approval)` after successful posting; replay returns `REAPPROVAL_REQUIRED` and creates no second ERP record. New regression test. |
| Flow result carried no transaction or approval id, so audit/graph stages had to fabricate ids | `FlowResult` now returns `transaction_id` and `approval_id`; the pipeline and evidence graph use them. |
| MCP was only tested for initialize/tools-list, never an actual tool call | live E2E now calls `adf_get_task` over stdio and asserts the record is returned. |
| CI ran unit tests only, with no end-to-end stage | CI now runs `scripts/adf_e2e.py` after pytest. |
| README still described Week 1 and the old layout | rewritten to describe the current modules, verification surfaces and honest production status. |
| New E2E scripts failed the lint gate (import order, long lines) | ruff clean; the plan gate caught it, which is the gate working as intended. |
| Guard denials from unit tests polluted the tracked evidence file (69 records, 3 real) | `record_denial` now writes only when the hook payload carries a session id; tests and direct probes are side-effect free. |

## Evidence

- `evidence/e2e/local.json` — deterministic pipeline report
- `evidence/e2e/live-e2e.json` — eight-stage live report with timestamps
- `evidence/plan/status.json` — 61/61 plan sessions
- CI run on the commit that adds the E2E step

## Excluded (unchanged)

Production identity, production deployment/canary, production SLO traffic,
external notarisation (CF-05), and the parked B-EXT-1..5 trust track. These are
external dependencies, not missing code paths.
