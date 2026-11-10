# Architecture Rules

## Module boundaries

- `adf.models` — domain models only; no I/O.
- `adf.core` — Week 1 state machine and retry policy; no planning imports.
- `adf.planning` — graph, CPM, requirements, objectives, assumptions, plans,
  validation, planner loop. Depends on models, never on harness.
- `adf.harness` — evidence, execution state, recovery. Depends on planning
  models only where a task/plan id is carried.
- `adf.mcp` — read-only adapters; never imports harness mutation paths.

Dependency direction is one-way: models ← core ← planning ← harness. A module
must not import upward.

## Decisions

- Every architectural choice with consequences is recorded in `docs/adr/`
  (ADF-ADR-NNN). An ADR needs Status, Context, Decision, Alternatives,
  Rationale, Consequences and Validation.
- Keep deterministic policy in code with tests, not in prose.

## Prohibited

- Importing `adf.harness` from `adf.models` or `adf.core`.
- Adding a second state machine that contradicts Week 1's task machine.
- Introducing a framework without an ADR.
