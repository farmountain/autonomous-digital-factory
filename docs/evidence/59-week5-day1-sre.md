# W5-D1 — SRE and reliability engineering

Date: 2026-11-11
Baseline: `2fd35f7` (Week 4 closed at `052cd1a`; Session 1 added the failure model)
Scope: Day 1 of the Week 5 programme — measurable reliability and the policy that
applies when reliability deteriorates.

## What was added

    src/adf/reliability/slo.py              SLI/SLO definitions, measurement, config loader
    src/adf/reliability/error_budget.py     budget arithmetic + exhaustion policy
    src/adf/reliability/health.py           liveness/readiness, fail-closed on unknown
    src/adf/reliability/recovery_metrics.py recovery counters and rates
    config/reliability/slo.yaml             6 SLIs with numerator/denominator/window/exclusions
    config/reliability/alerts.yaml          4 alerts, each with severity/owner/runbook/response
    config/reliability/error_budget_policy.yaml  FREEZE_RELEASES on exhaustion

## SLIs (config/reliability/slo.yaml)

| SLI | Numerator | Denominator | Window | Target |
|---|---|---|---|---|
| workflow_completion | workflows DONE within budget | workflows authorised to execute | 7d | 0.995 |
| task_acceptance | tasks VERIFIED with verifier ok | tasks that reached EXECUTING | 7d | 0.99 |
| recovery_success | recoveries DONE with one effect per task | recovered runs | 7d | 0.99 |
| evidence_completeness | accepted tasks whose evidence digest resolves | accepted tasks | 7d | 1.0 |
| approval_latency_compliance | runs approved inside the policy window | runs needing approval | 7d | 0.98 |
| release_success | releases completing canary | releases started | 30d | 0.95 |

Exclusions are named per SLI (operator cancellation, OUTCOME_UNKNOWN pending
reconciliation, maintenance windows, dependency outages outside ADF control).
Targets are starting experiments, not measured commitments.

## Deliberate corrections to the teaching example

1. Event-count budgets and time-based availability budgets are not
   interchangeable; each SLI above states its own unit, window and exclusions.
2. An empty window yields `ratio=None`, `met=None`, `insufficient_data=True`.
   Missing data is never reported as 100% availability.
3. An exhausted budget is a policy decision (`FREEZE_RELEASES` by default), not a
   dashboard reading: it blocks new work and is recorded, not interpreted.
4. Burn-rate severity is separate from exhaustion: warning at 0.5x the allowance,
   critical at 1.0x, exhaustion always critical.

## Readiness semantics

- `live` depends only on the process.
- `ready` is false when any critical dependency is not HEALTHY — including
  UNKNOWN. A service that cannot see Postgres or the ledger is not ready.
- Degraded critical dependencies block readiness; non-critical ones do not.
- Recording health for an unregistered dependency raises instead of inventing it.

## Acceptance criteria

| Criterion | Test | Verdict |
|---|---|---|
| Numerator, denominator, window, exclusions explicit | `test_repository_config_loads_and_is_coherent` | PASS |
| Empty sample handled without a false 100% | `test_empty_window_is_not_perfect_availability` | PASS |
| Exclusions reduce the denominator; over-exclusion rejected | `test_exclusions_leave_the_denominator`, `test_exclusion_larger_than_sample_is_rejected` | PASS |
| Boundary: exhausted at exactly zero remaining | `test_exhausted_at_exactly_zero_remaining` | PASS |
| Burn rate and severities | `test_burn_rate_compares_bad_rate_to_allowance`, `test_warning_and_critical_burn_rate_severities` | PASS |
| Exhaustion invokes the documented policy | `test_policy_freezes_releases_on_exhaustion`, `test_alert_only_does_not_block_work` | PASS |
| Health does not claim ready with unknown critical state | `test_unknown_critical_dependency_blocks_readiness` | PASS |
| Retries bounded, unknown outcome not retried | Session 1 suite (`test_reliability_model.py`) | PASS |
| Circuit breaker CLOSED/OPEN/HALF_OPEN | `tests/test_reliability_backoff.py` | PASS |
| Alerts carry severity, owner, runbook, response | `test_every_alert_has_severity_owner_runbook_and_response_time` | PASS |
| 100% statement/branch on `adf.reliability` | `pytest --cov=adf.reliability --cov-branch` | PASS (427 stmts, 124 branches) |

## Not measured

- Real SLO compliance: no production traffic exists. The numbers above are
  definitions plus unit-tested arithmetic, not measurements.
- Alert delivery to a paging system: configuration is validated, routing is not.
- Error-budget automation against the control plane: `blocks_new_work` is a
  computed flag; enforcement is wired in Day 7's capstone, not yet in the graph.
- Distributed breaker state: the breaker is per-process.

## Evidence

- `config/reliability/*.yaml` — committed configuration.
- `tests/test_slo.py`, `tests/test_error_budget.py`, `tests/test_health.py`,
  `tests/test_recovery_metrics.py` — 37 tests.
- Full suite: 632 tests, Ruff clean.
