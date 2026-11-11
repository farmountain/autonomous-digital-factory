# ADF-ADR-014: Cost and Resource Governance

## Status
Accepted (Week 5)

## Context
Agents can consume unbounded model, tool and time budget.

## Decision
Four budget scopes (workflow/task/agent/tool) with atomic reservation, durable counters surviving restart, and refusal before an action when exhausted.

## Alternatives
Mutable in-memory counters; estimating cost only after the call.

## Consequences
Reconciled billing and per-model usage events are NOT IMPLEMENTED; reservations are estimates.

## Security impact
An exhausted budget stops execution before an external effect.

## Tests
tests/test_budget.py
