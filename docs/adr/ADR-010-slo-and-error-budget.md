# ADF-ADR-010: SLO and Error Budget

## Status
Accepted (Week 5)

## Context
Reliability was unmeasured; dashboards would be invented numbers.

## Decision
Define SLIs with explicit numerator/denominator/window/exclusions; empty windows report None; exhaustion triggers a documented policy (FREEZE_RELEASES).

## Alternatives
Targets without measurement definitions; a single availability ratio for all journeys.

## Consequences
Targets are experiments until measured; the policy blocks new work, not in-flight runs.

## Security impact
Budget exhaustion is a platform decision, not an agent choice.

## Tests
tests/test_slo.py; tests/test_error_budget.py
