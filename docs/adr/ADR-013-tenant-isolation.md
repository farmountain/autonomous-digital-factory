# ADF-ADR-013: Tenant Isolation

## Status
Accepted (Week 5)

## Context
One customer's data, effects or budgets must not be visible to another.

## Decision
Tenant context from the authenticated principal, explicit on every call; rows keyed and filtered by tenant; PostgreSQL RLS contract with FORCE ROW LEVEL SECURITY.

## Alternatives
Agent-supplied tenant id; shared tables without RLS.

## Consequences
RLS execution is NOT TESTED; checkpoints are not tenant-scoped yet.

## Security impact
Cross-tenant access is denied at the data boundary, not by prompt.

## Tests
tests/test_isolation.py; tests/test_rls_contract.py
