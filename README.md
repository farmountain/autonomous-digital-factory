# Autonomous Digital Factory (ADF)

Evidence-driven engineering foundation: strong-typed models, a guarded task
state machine, an evidence-based acceptance gate, a repeatable environment and
automated tests.

## Getting Started

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Run the test suite:

```bash
pytest --cov=adf --cov-branch --cov-report=term-missing
ruff check .
ruff format --check .
```

Bring up PostgreSQL:

```bash
docker compose up -d
set -a; source .env; set +a
python scripts/db_smoke_test.py
```

## Layout

```
src/adf/models/    Task, Artifact, Evidence (frozen Pydantic models)
src/adf/core/      Finite state machine + acceptance gate
src/adf/planning/  DAG, CPM, requirements, objectives, assumptions, plans
src/adf/harness/   Evidence collection, execution state, failure recovery
src/adf/mcp/       Read-only MCP server (5 tools, no write path)
src/adf/control/   LangGraph control plane: verification, approval, effects
src/adf/reliability/  Failure model, bounded retry, circuit breaker, events
.claude/           Rules, skills, subagents and hook settings
docker/, compose   Least-privilege verifier sandbox
examples/          Expense Management capstone (12-task DAG, 10 criteria)
tests/             Unit + adversarial tests
docs/adr/          Architecture Decision Records
docs/evidence/     Week 1 execution evidence
scripts/           Smoke tests and the Week 1 integration lab
```

## Scope

Week 1 builds the engineering foundation only. It does not run agents, does
not integrate LangGraph/MCP, and does not claim that a passing unit test proves
an artifact is genuinely correct — see ADR-002.
