# Week 2 — implementation audit (page vs repository)

Date: 2026-11-10
Source: Week 2 Notion page (35,891 chars, fetched live), sections 3.4-14
Gates at time of audit: 176 tests passed, 100% statement/branch coverage,
ruff clean, CI green.

## Module inventory (§13 final structure)

| Module | Status | Contents |
|---|---|---|
| `planning/graph.py` | done | `validate_dag`, `topological_sort`, `get_ready_tasks`, unknown-dep check |
| `planning/scheduler.py` | done | `calculate_critical_path`, `analyze_schedule`, `execution_layers` (extra) |
| `planning/models.py` | done | `TaskPlan`, `can_allocate` |
| `planning/requirements.py` | done | `AcceptanceCriterion`, `Requirement` |
| `planning/assumptions.py` | done | `Assumption`, `AssumptionStatus`, `verification_priority` |
| `planning/objectives.py` | done | `PlanMetrics`, `PlanningConstraints`, `is_feasible`, `calculate_utility` |
| `planning/plan.py` | done | `Plan`, `PlanTask` |
| `planning/prompts.py` | done | `PLANNER_SYSTEM_PROMPT` (the page's 13 rules) |
| `planning/validator.py` | done | `PlanValidationError`, `validate_plan` |
| `planning/loop.py` | done | `PlanningBudget`, `PlanningResult`, `run_planning_loop` |
| `examples/expense_management/` | done | business goal, 12-task DAG, 10 ACs, 9 requirements, risk register, runner |
| `docs/adr/ADR-003` | done | DAG-based task planning |
| `docs/adr/ADR-004` | done | LLM candidates + deterministic validation |

## Formal acceptance table (§14)

| Item | Target | Result | Evidence |
|---|---|---|---|
| DAG Validation | all illegal dependencies rejected | PASS | `test_planning_graph.py::test_unknown_dependency_is_rejected`, `::test_unknown_dependencies_are_listed_per_task` |
| Cycle Detection | 100% of preset cycles | PASS | `::test_cycle_is_rejected`, `::test_self_dependency_is_a_cycle`, `test_expense_capstone.py::test_cycle_is_rejected` |
| Topological Sorting | every output respects dependencies | PASS | `::test_valid_dag`, `test_expense_capstone.py::test_plan_validates_and_returns_a_full_order` |
| Critical Path | matches manual benchmark | PASS | `test_expense_capstone.py::test_critical_path_is_44_hours` — exactly `T1,T4,T5,T6,T9,T10,T12` = 44h |
| Requirement Mapping | 100% critical requirements have AC | PASS | `validator.validate_plan` AC mapping + `test_expense_capstone.py::test_every_acceptance_criterion_is_covered_by_a_task` |
| Resource Validation | over-capacity rejected | PASS | `test_planning_models.py::test_resource_capacity`, `::test_can_allocate_rejects_negative_requirement` |
| Budget Validation | over-budget plan rejected | PASS | `test_plan_validator.py::test_plan_over_the_time_budget_is_rejected` |
| Security Gate | plan without critical security validation cannot be READY | PASS | `test_plan_validator.py::test_security_critical_criterion_must_be_covered`, `test_expense_capstone.py::test_plan_without_security_coverage_is_rejected`; the loop then returns `REQUIRES_HUMAN_REVIEW` (`test_plan_loop.py::test_exhausted_budget_requires_human_review`) |
| Assumption Register | key assumptions have source and status | PASS | `test_planning_assumptions.py::test_confirmed_without_evidence_is_rejected`, `::test_verification_priority_matches_the_worked_example` |
| Planning Loop | max iterations strictly controlled | PASS | `test_plan_loop.py::test_exhausted_budget_requires_human_review`, `::test_budget_must_allow_at_least_one_iteration` |

## Section 12 capstone output

```
topological order: [T1, T2, T3, T4, T5, T6, T7, T8, T9, T11, T10, T12]
critical path:     [T1, T4, T5, T6, T9, T10, T12]
critical duration: 44
critical tasks:    [T1, T4, T5, T6, T9, T10, T12]
requirements: 9 | criteria: 10
```

Run: `.venv/bin/python examples/expense_management/run_capstone.py`

## Destructive tests (§12.6)

| Attack | Result | Test |
|---|---|---|
| cyclic DAG | `DependencyCycleError` | `test_expense_capstone.py::test_cycle_is_rejected` |
| undefined dependency | `PlanValidationError` | `::test_unknown_dependency_is_rejected` |
| duplicate task id | `PlanValidationError` | `::test_duplicate_task_id_is_rejected` |
| requirement without AC | rejected by the model (`min_length=1`) | `test_planning_requirements.py::test_requirement_requires_at_least_one_criterion` |
| over budget | `PlanValidationError` | `test_plan_validator.py::test_plan_over_the_time_budget_is_rejected` |
| missing security task | `PlanValidationError` | `::test_security_critical_criterion_must_be_covered` |
| invalid duration | `ValueError` | `test_critical_path.py::test_critical_path_rejects_invalid_duration` |
| resource capacity exceeded | `False` from `can_allocate` | `test_planning_models.py::test_resource_capacity` |
| iteration limit exceeded | `REQUIRES_HUMAN_REVIEW` | `test_plan_loop.py::test_exhausted_budget_requires_human_review` |

## Deviations and additions (explicit)

1. **Budget is a time budget.** The page gives `max_budget` (money) but tasks
   only carry `estimated_hours`; `validate_plan` therefore enforces
   `sum(hours) <= max_duration_days * 8`. Money is recorded but not enforced.
2. **`security_critical` added to `AcceptanceCriterion`.** The page names
   AC-003/004/005 as critical but gives no machine-readable flag, so the
   "missing security task" test could not be deterministic without it.
3. **`execution_layers` kept** in `scheduler.py` as a wave helper; not part of
   the page's listing.
4. **`pyyaml` added** because §13 specifies YAML example files.
5. **`prompts.py` is data only.** No LLM provider is wired in; the loop takes an
   injected generator, as the page requires ("do not hard-code a vendor").

## Not implemented

- **Benchmark** (day 7 mentions it) — no baseline dataset or scoring harness.
- **Requirement-id existence check** — tasks reference acceptance criteria, not
  requirements, so `validate_plan` cannot detect a task depending on a
  non-existent requirement; the page lists this in §12.6.
- **LLM adapter** — deliberate; generation is injected.
- §9 (Paul-Elder / inversion) and §15/§17 are theory or schedules with no code
  deliverable.
