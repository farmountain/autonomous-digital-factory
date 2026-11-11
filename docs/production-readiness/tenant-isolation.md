# Tenant isolation

Tenant context comes from the authenticated principal and is passed explicitly;
every row is keyed and filtered on tenant_id, so a reused connection cannot leak
the previous tenant. PostgreSQL RLS contract: ENABLE + FORCE ROW LEVEL SECURITY,
policy on `current_setting('adf.tenant_id', true)`, separate application and
migration roles.

RLS execution against a live PostgreSQL is NOT TESTED; the SQL is validated
statically. LangGraph checkpoints are not tenant-scoped yet.

Evidence: src/adf/governance/tenant.py, docker/postgres/001_tenant_rls.sql,
tests/test_isolation.py, tests/test_rls_contract.py.
