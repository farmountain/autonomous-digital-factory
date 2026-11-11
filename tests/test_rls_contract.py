"""PostgreSQL RLS contract (Week 5 Day 4).

The SQL is validated statically; executing it against a live PostgreSQL instance
is NOT TESTED in this environment and is recorded as such in the assessment.
"""

from pathlib import Path

SQL = Path("docker/postgres/001_tenant_rls.sql").read_text()


def test_rls_is_enabled_and_forced():
    assert "ENABLE ROW LEVEL SECURITY" in SQL
    assert "FORCE ROW LEVEL SECURITY" in SQL


def test_policy_filters_on_a_transaction_scoped_tenant_setting():
    assert "current_setting('adf.tenant_id', true)" in SQL
    assert "WITH CHECK" in SQL


def test_application_role_is_separate_from_the_migration_role():
    assert "CREATE ROLE adf_app" in SQL
    assert "CREATE ROLE adf_migrator" in SQL
    assert "TO adf_app" in SQL


def test_policy_is_not_permissive_by_default():
    assert "CREATE POLICY tenant_isolation" in SQL
    assert "USING (true)" not in SQL
