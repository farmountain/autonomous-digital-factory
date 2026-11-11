# W5-D4 — Tenant isolation and cost governance

Date: 2026-11-11
Baseline: `9d1a060` (W5-D3)

## Tenant isolation

- `TenantContext` is derived from the authenticated principal and passed
  explicitly to every call; there is no ambient session tenant.
- `TenantStore` keys every row on `tenant_id` and filters every query on it.
  A reused connection cannot leak the previous tenant because the tenant is a
  bound parameter on each statement.
- `TenantContext.require()` rejects a mismatched resource at the boundary.
- PostgreSQL RLS contract in `docker/postgres/001_tenant_rls.sql`: RLS enabled,
  `FORCE ROW LEVEL SECURITY`, policy keyed on
  `current_setting('adf.tenant_id', true)`, separate `adf_app` and `adf_migrator`
  roles.

| Test | Assertion |
|---|---|
| `test_tenant_cannot_read_another_tenants_item` | cross-tenant read returns None |
| `test_tenant_cannot_overwrite_another_tenants_item` | writes are partitioned |
| `test_a_reused_connection_does_not_leak_tenant_context` | 5 interleaved reads, no leakage |
| `test_effects_are_partitioned_by_tenant` | same effect key, different state per tenant |
| `test_cross_tenant_require_raises` | boundary rejection |

## Cost governance

- Four scope levels: `workflow`, `task`, `agent`, `tool`.
- `BudgetLedger.reserve()` is one `BEGIN IMMEDIATE` transaction; a reservation
  that would exceed the limit returns False without charging.
- Counters are durable in SQLite: a restart cannot reset a budget.
- `release()` returns an unused reservation and never goes below zero.
- An unknown scope raises `KeyError`; there is no implicit default budget.

| Test | Assertion |
|---|---|
| `test_reservation_beyond_limit_is_refused_without_charging` | no partial charge |
| `test_exact_limit_is_allowed` | boundary accepted |
| `test_budget_survives_restart` | durable across reopen |
| `test_concurrent_reservations_cannot_overspend` | 20 threads × 10 units, limit 100 → exactly 10 grants, spent 100 |
| `test_a_failure_mid_transaction_rolls_back_the_reservation` | injected failure leaves spent at 0 |
| `test_rollback_failure_does_not_mask_the_original_error` | original error preserved |

## Acceptance criteria

| Criterion | Verdict |
|---|---|
| Cross-tenant access denied at the data boundary | PASS (SQLite store + policy tenant binding) |
| Connection reuse cannot leak tenant context | PASS |
| Budget enforcement atomic under concurrency | PASS (threaded test) |
| Exhausted budget blocks before the action | PASS at ledger level; graph wiring is Day 7 |
| Restart cannot reset a budget | PASS |
| Usage attributable to tenant/workflow/task/agent/tool | PARTIAL — scopes and tenant keys exist; no usage-event schema yet |
| Estimated cost distinguished from reconciled billing | NOT IMPLEMENTED |
| PostgreSQL RLS executed against a live database | NOT TESTED — SQL is checked statically only |

## Honest limits

1. RLS SQL is a contract, not an execution result. No PostgreSQL instance was
   started for this day; the test asserts the SQL contains the required clauses.
2. The budget ledger reserves cost; it does not yet observe real provider
   billing, and there is no usage-event table attributing tokens per model call.
3. Tenant isolation is implemented for the control store and effects table. The
   LangGraph checkpoint store is not tenant-scoped in this increment.
4. No memory/vector store exists yet, so memory isolation is not tested.
5. Coverage: 174 statements at 100% statement; one defensive branch remains in
   `TenantContext.__post_init__`.
