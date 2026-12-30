-- Saved answers are shared only within one tenant and one set of permissions.

CREATE TABLE answer_cache (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id  text NOT NULL,
    labels     text NOT NULL DEFAULT current_setting('app.allowed_labels', true),
    signature  text NOT NULL,
    documents  text NOT NULL,
    embedding  vector(384) NOT NULL,
    answer     jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE answer_cache ENABLE ROW LEVEL SECURITY;
ALTER TABLE answer_cache FORCE ROW LEVEL SECURITY;

CREATE POLICY same_access ON answer_cache
    USING (
        tenant_id = current_tenant()
        AND labels = current_setting('app.allowed_labels', true)
    );
GRANT SELECT, INSERT ON answer_cache TO supply_risk_app;

-- One row per question, without its text.
CREATE TABLE answer_requests (
    request_id text PRIMARY KEY,
    tenant_id  text NOT NULL,
    cache      text NOT NULL CHECK (cache IN ('hit', 'miss', 'not_cacheable')),
    tier       text,
    escalated  boolean NOT NULL,
    latency_ms integer NOT NULL,
    waited_ms  integer NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE answer_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE answer_requests FORCE ROW LEVEL SECURITY;

CREATE POLICY add_request ON answer_requests FOR INSERT
    WITH CHECK (tenant_id = current_tenant());
CREATE POLICY read_requests ON answer_requests FOR SELECT USING (
    tenant_id = current_tenant()
    AND current_setting('app.role', true) = 'administrator'
);
GRANT SELECT, INSERT ON answer_requests TO supply_risk_app;

ALTER TABLE llm_calls ADD COLUMN request_id text NOT NULL DEFAULT '';
