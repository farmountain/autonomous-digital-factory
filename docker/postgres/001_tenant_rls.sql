-- Tenant isolation for PostgreSQL deployments.
-- The application role is separate from the migration role, and RLS is forced so
-- the table owner cannot bypass it either.
CREATE ROLE adf_app NOLOGIN;
CREATE ROLE adf_migrator NOLOGIN;

CREATE TABLE IF NOT EXISTS tenant_items (
    tenant_id TEXT NOT NULL,
    item_id TEXT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (tenant_id, item_id)
);

ALTER TABLE tenant_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_items FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON tenant_items
    USING (tenant_id = current_setting('adf.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('adf.tenant_id', true));

GRANT SELECT, INSERT, UPDATE, DELETE ON tenant_items TO adf_app;
GRANT ALL ON tenant_items TO adf_migrator;
