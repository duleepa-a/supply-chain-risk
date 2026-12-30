-- Notes a model proposes on an investigation. They stay pending until a person
-- decides, and the application cannot insert an already approved one.

CREATE TABLE investigation_notes (
    id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    investigation_id text NOT NULL REFERENCES investigations ON DELETE CASCADE,
    tenant_id        text NOT NULL,
    user_email       text NOT NULL,
    role             text NOT NULL,
    note             text NOT NULL CHECK (length(note) BETWEEN 1 AND 1000),
    status           text NOT NULL DEFAULT 'pending'
                     CHECK (status IN ('pending', 'approved', 'rejected')),
    created_at       timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE investigation_notes ENABLE ROW LEVEL SECURITY;
ALTER TABLE investigation_notes FORCE ROW LEVEL SECURITY;

CREATE POLICY own_notes ON investigation_notes
    USING (
        tenant_id = current_tenant()
        AND user_email = current_setting('app.user_email', true)
        AND role = current_setting('app.role', true)
    )
    WITH CHECK (
        tenant_id = current_tenant()
        AND user_email = current_setting('app.user_email', true)
        AND role = current_setting('app.role', true)
        -- Only visible investigations pass, so another user's cannot be used.
        AND EXISTS (
            SELECT 1 FROM investigations AS i WHERE i.id = investigation_id
        )
    );
GRANT SELECT, UPDATE (status) ON investigation_notes TO supply_risk_app;
GRANT INSERT (investigation_id, tenant_id, user_email, role, note)
    ON investigation_notes TO supply_risk_app;
