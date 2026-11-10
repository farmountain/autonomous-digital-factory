# ADF-ADR-003: DAG-based Task Planning

## Status

Accepted (Week 2)

## Context

Business goals arrive as prose. A natural-language task list reads plausibly but
carries no enforceable ordering: authentication may be listed after the APIs
that need it, a schema may follow the code that reads it, and nothing in the
text says which items may run concurrently. Week 1 established that a Task is a
controlled state machine; Week 2 needs a structure that can be *validated*
before any task enters that machine.

## Decision

Represent plans as a directed acyclic graph over task ids.

1. `validate_dag` builds edges dependency -> task and rejects cycles
   (`DependencyCycleError`).
2. Every dependency must name a task that exists in the plan
   (`UnknownDependencyError`, a `ValueError` subclass); an undefined id is never
   silently created as a node.
3. `topological_sort` produces a legal execution order.
4. `get_ready_tasks` exposes the set that may start now.
5. `execution_layers` groups tasks into dependency-safe waves.

## Alternatives

1. **Natural-language ordered list** — rejected: no cycle detection, no
   parallelism information, no machine check.
2. **Implicitly create a node for every dependency id** — rejected: an unknown
   id would look like a completed upstream task; the plan would validate while
   referring to work that does not exist.
3. **DAG with runtime-only cycle detection** — rejected: failures would surface
   at execution time, after cost has been spent.

## Rationale

A DAG is the smallest structure that can express ordering, parallelism and
invalidity at once, and both checks are O(V+E).

## Consequences

- Plans must be fully enumerated before execution; exploratory work has to be
  modelled as explicit tasks.
- Dynamic dependencies require re-planning, not mutation of a running graph.
- Parallelism is a *permission*, not a promise: resource and conflict
  constraints can still serialize independent tasks.

## Validation

- `tests/test_planning_graph.py` — cycle, self-dependency, unknown dependency,
  empty plan, ready-set semantics, 11-edge behaviour.
- `tests/test_planning_cpm.py` — execution waves and critical path.
- `tests/test_expense_capstone.py::test_cycle_is_rejected`,
  `::test_unknown_dependency_is_rejected`.
- `scripts/verify_models.py` and the full suite run in CI.
