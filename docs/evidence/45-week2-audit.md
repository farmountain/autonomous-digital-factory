# Week 2 audit — Mathematical Reasoning & Autonomous Planning Engine

Date: 2026-11-11
Repo: `55d8c89` inspected, fixes in the commit that adds this file
Raw log: `docs/evidence/45-week2-audit.txt`
Artifact: `examples/expense_management/execution_plan.json`,
`evidence/week2/execution_plan.json`

## Audit finding

Week 2 was not unimplemented. The modules existed, were exercised, and sat at
100% statement and branch coverage. What was missing was end-to-end evidence:
the capstone printed five of the ten required outputs, and three capabilities
(Goal, Bayesian update, explicit inversion) had no implementation at all.

| Capability | Module | Tests | Before | After |
|---|---|---|---|---|
| Goal and planning models | `planning/goal.py`, `planning/plan.py` | `test_planning_goal.py`, `test_expense_capstone.py` | MISSING (goal was a string) | PASS |
| Requirement + AC models, traceability | `planning/requirements.py` | `test_planning_requirements.py`, capstone traceability test | PARTIAL (dangling ids possible) | PASS |
| Task DAG | `planning/graph.py` | `test_planning_graph.py` | PASS | PASS |
| Topological sorting | `planning/graph.py` | `test_planning_graph.py` | PASS | PASS |
| Critical path method | `planning/scheduler.py` | `test_planning_cpm.py`, `test_critical_path.py` | PASS | PASS |
| Resource constraints | `planning/models.py`, capstone `resource_report` | `test_planning_models.py`, overflow test | PARTIAL (no plan-level check) | PASS |
| Multi-objective optimisation | `planning/objectives.py` | `test_planning_objectives.py`, capstone objectives test | PASS (not exercised) | PASS |
| Bayesian reasoning | `planning/assumptions.py` | `test_planning_goal.py` | MISSING (priority heuristic only) | PASS |
| Paul-Elder / inversion | `risk_register.yaml` + verification priority | `test_expense_capstone.py` | PARTIAL | PARTIAL |
| LLM plan schema | `planning/plan.py`, `planning/prompts.py` | `test_planning_prompts.py`, `test_plan_validator.py` | PASS | PASS |
| Plan validator | `planning/validator.py` | `test_plan_validator.py`, negative checks | PASS | PASS |
| ReAct planning loop | `planning/loop.py` | `test_plan_loop.py` | PASS | PASS |
| Expense Management capstone | `examples/expense_management/` | `test_expense_capstone.py` | PARTIAL (5/10 outputs) | PASS (10/10) |

## The ten required outputs, as executed

```
1. goal:               Build an enterprise Expense Management System | 4 success measures
2. requirements:       9 | criteria: 10
3. tasks:              12 nodes, 26 edges
4. dag:                acyclic= True unknown= []
5. topological order:  T1 T2 T3 T4 T5 T6 T7 T8 T9 T11 T10 T12
6. critical path:      T1 T4 T5 T6 T9 T10 T12 -> 44 h
7. resources:          feasible= True violations= 0
8. risks/assumptions:  3 risks, 2 assumptions
9. objectives:         utility= 0.572 hard_constraints= True
10. plan digest:       8ad7a7a0...
```

The artifact carries requirements, criteria, traceability, tasks, DAG counts,
the order, critical path and duration, per-wave resource demand, the risk and
assumption registers, the objective evaluation, and a SHA-256 digest over the
canonical JSON.

## Invalid plans are rejected, not repaired

```
cycle:                       DependencyCycleError: Task dependency graph contains a cycle.
unknown dependency:          PlanValidationError: Unknown dependencies for T1: ['GHOST']
over budget:                 PlanValidationError: Plan exceeds the time budget: 70.0h > 8.0h
security coverage removed:   PlanValidationError: Plan does not cover security-critical
                             acceptance criteria: ['AC-003', 'AC-004', 'AC-005']
```

## What is still not proven

1. **Inversion / Paul-Elder is PARTIAL.** Risks carry probability, impact,
   mitigation and a verification priority, but there is no per-requirement
   inversion checklist ("how could this fail?") and no pre-mortem step that a
   validator enforces.
2. **No live LLM generation.** `prompts.py` holds the planner prompt as data and
   `loop.py` is tested with injected generators; no session actually asked a
   model to produce a plan and then validated it. That belongs with the Week 3
   harness, not here.
3. **No tool-using ReAct loop.** The loop is generate -> validate -> revise with
   a bounded budget; it does not take actions between iterations.
4. **Effort estimates are fixture data.** The 44-hour path is correct for the
   supplied estimates; nothing here proves those estimates.

## Gate

299 tests, 100% statement (600) and branch (146) coverage of `src/adf`, Ruff
clean, container suite green.
