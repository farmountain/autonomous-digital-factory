# Autonomous Digital Factory (ADF)

Evidence-driven engineering and business operations: typed task state, verified
planning, tenant-isolated execution, asset and invoice workflows, outcome
contracts, audit chains and release gates. A result is accepted only when an
executable check proves it.

## Current state

- 61/61 plan-session gates pass (`scripts/adf_plan_gate_runner.py --all`).
- 1,478+ tests; ruff clean; CI on every push.
- Live agent execution is proven: Claude Code implemented and verified
  `CLAUDE-EXEC-1`, and ADF-50 ran through live sessions. See
  `docs/planning/CLAUDE-CODE-PROOF.md`.
- Production certification is NOT claimed: identity provider, production
  deployment, external notarisation and production SLO traffic remain open.
  `deployment_allowed` is false. See `docs/planning/GAP-CLOSURE.md`.

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

pytest -q
ruff check . && ruff format --check .
python scripts/adf_e2e.py --evidence evidence/e2e/local.json
python scripts/adf_plan_gate_runner.py --all
```

Optional live services:

```bash
docker compose up -d postgres                 # PostgreSQL 17
export ADF_TEST_DATABASE_URL=postgresql://adf:<password>@localhost:5432/adf
export ADF_OTLP_ENDPOINT=http://127.0.0.1:4318
export ADF_OTEL_FILE=/tmp/adf-otel-out.json
python scripts/adf_live_e2e.py                # pipeline, verifier, MCP, DB, OTLP, canary
```

## Layout

```
src/adf/planning/     requirements, objectives, DAG/CPM, plan validation
src/adf/control/      authorisation, effects, evidence lifecycle, live models
src/adf/harness/      execution state, evidence capture, recovery
src/adf/mcp/          read-only MCP server (5 tools, no write path)
src/adf/cec/          constitution, hooks, controller, live Claude Code sessions
src/adf/tenants/      tenant context, RLS, scheduler, locks, recovery
src/adf/evaluation/   contracts, ADF-50 benchmark, live runner, regression
src/adf/memory/       promotable memory plus the real HipCortex HTTP adapter
src/adf/outcomes/     outcome contracts and effect assessment
src/adf/business/     matching, approvals, saga, invoice-to-pay, evidence graph
src/adf/network/      capability graph, trust, negotiation, settlement, logistics
src/adf/optimization/ network state, matching, reputation, causal, twin
src/adf/ops/          SBOM, provenance, canary/rollback, OTLP, SLO
src/adf/e2e/          end-to-end business + control-plane scenario
.claude/              Claude Code rules, subagents, skills, hook settings
docs/planning/        plan manifest, gate ledger, gap closure, Claude Code proof
docs/adr/             architecture decisions
tests/                unit, adversarial, plan-session and end-to-end tests
```

## Verification surfaces

| Command | Proves |
|---|---|
| `pytest -q` | unit, adversarial, plan-session and E2E tests |
| `scripts/adf_e2e.py` | tenancy, approval, posting, graph, audit, outcome, release, CEC |
| `scripts/adf_live_e2e.py` | verifier CLI, MCP stdio, plan gate, PostgreSQL RLS, OTLP, canary/SLO |
| `scripts/adf_plan_gate_runner.py --all` | 61 session gates with evidence records |
| `scripts/adf50_live.py` | ADF-50 through live Claude Code sessions |

A passing test does not prove an artifact is genuinely correct; the verifier is
independent and the evidence is retained. See ADR-002.
