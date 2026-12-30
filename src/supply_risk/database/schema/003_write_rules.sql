-- What the application may write. It can add documents and audit entries,
-- and can never change or delete them.

CREATE POLICY add_document ON documents FOR INSERT
    WITH CHECK (tenant_id = current_tenant());
CREATE POLICY add_chunk ON chunks FOR INSERT
    WITH CHECK (tenant_id = current_tenant());
GRANT INSERT ON documents, chunks TO supply_risk_app;

ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_log FORCE ROW LEVEL SECURITY;

-- Nobody can write an entry in another user's name.
CREATE POLICY add_entry ON audit_log FOR INSERT WITH CHECK (
    tenant_id = current_tenant()
    AND user_email = current_setting('app.user_email', true)
    AND role = current_setting('app.role', true)
);
CREATE POLICY read_entries ON audit_log FOR SELECT USING (
    tenant_id = current_tenant()
    AND current_setting('app.role', true) = 'administrator'
);
GRANT SELECT, INSERT ON audit_log TO supply_risk_app;

-- The one permitted change: an administrator gives an unreviewed document
-- its label. Sections marked sensitive by a rule are never loosened.
CREATE FUNCTION release_document(target text, new_label text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = supply_risk, pg_temp
AS $$
BEGIN
    IF current_setting('app.role', true) IS DISTINCT FROM 'administrator'
       OR new_label NOT IN ('general', 'pricing', 'customer') THEN
        RETURN false;
    END IF;

    UPDATE documents SET label = new_label
    WHERE tenant_id = current_tenant() AND id = target AND label = 'unreviewed';
    IF NOT FOUND THEN
        RETURN false;
    END IF;

    UPDATE chunks SET label = CASE
        WHEN rule_label IS NULL THEN new_label
        WHEN new_label IN ('general', rule_label) THEN rule_label
        ELSE 'unreviewed'
    END
    WHERE tenant_id = current_tenant() AND document_id = target;
    RETURN true;
END;
$$;

REVOKE ALL ON FUNCTION release_document FROM PUBLIC;
GRANT EXECUTE ON FUNCTION release_document TO supply_risk_app;

ALTER TABLE llm_calls ENABLE ROW LEVEL SECURITY;
ALTER TABLE llm_calls FORCE ROW LEVEL SECURITY;

CREATE POLICY add_call ON llm_calls FOR INSERT
    WITH CHECK (tenant_id = current_tenant());
CREATE POLICY read_calls ON llm_calls FOR SELECT USING (
    tenant_id = current_tenant()
    AND current_setting('app.role', true) = 'administrator'
);
GRANT SELECT, INSERT ON llm_calls TO supply_risk_app;
