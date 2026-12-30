-- A report is visible only to the person who ran it, in the same role,
-- because it may contain anything that role could read.

CREATE TABLE investigations (
    id         text PRIMARY KEY,
    tenant_id  text NOT NULL,
    user_email text NOT NULL,
    role       text NOT NULL,
    status     text NOT NULL,
    report     jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE investigations ENABLE ROW LEVEL SECURITY;
ALTER TABLE investigations FORCE ROW LEVEL SECURITY;

CREATE POLICY own_investigations ON investigations
    USING (
        tenant_id = current_tenant()
        AND user_email = current_setting('app.user_email', true)
        AND role = current_setting('app.role', true)
    );
GRANT SELECT, INSERT, UPDATE (status, report) ON investigations TO supply_risk_app;
