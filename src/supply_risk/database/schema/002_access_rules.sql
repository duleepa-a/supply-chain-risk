-- Row-level security. The API sets app.tenant_id and app.allowed_labels in
-- each transaction. If either is missing, no rows are returned.

CREATE FUNCTION current_tenant() RETURNS text
LANGUAGE sql STABLE
RETURN current_setting('app.tenant_id', true);

CREATE FUNCTION can_read_label(label text) RETURNS boolean
LANGUAGE sql STABLE
RETURN label = ANY (
    string_to_array(current_setting('app.allowed_labels', true), ',')
);

-- Protects one table. label_sql is a column name or a quoted fixed label.
CREATE PROCEDURE protect_table(target regclass, label_sql text)
LANGUAGE plpgsql AS $$
BEGIN
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', target);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', target);
    EXECUTE format(
        'CREATE POLICY read_access ON %s FOR SELECT '
        'USING (tenant_id = current_tenant() AND can_read_label(%s))',
        target, label_sql
    );
    EXECUTE format('GRANT SELECT ON %s TO supply_risk_app', target);
END;
$$;

CALL protect_table('suppliers',       quote_literal('general'));
CALL protect_table('components',      quote_literal('general'));
CALL protect_table('supplier_parts',  quote_literal('general'));
CALL protect_table('products',        quote_literal('general'));
CALL protect_table('bom_lines',       quote_literal('general'));
CALL protect_table('stock_levels',    quote_literal('general'));
CALL protect_table('purchase_orders', quote_literal('general'));
CALL protect_table('shipments',       quote_literal('general'));
CALL protect_table('freight_options', quote_literal('general'));
CALL protect_table('supplier_prices', quote_literal('pricing'));
CALL protect_table('customer_orders', quote_literal('customer'));
CALL protect_table('documents',       'label');
CALL protect_table('chunks',          'label');

DROP PROCEDURE protect_table;

-- Login happens before the tenant is known. This function returns one user
-- by email, so the API never needs direct access to the users table.
CREATE FUNCTION find_user(login_email text)
RETURNS TABLE (email text, tenant_id text, role text, password_hash text)
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = supply_risk, pg_temp
AS $$
    SELECT u.email, u.tenant_id, u.role, u.password_hash
    FROM users AS u
    WHERE u.email = lower(login_email)
$$;

REVOKE ALL ON FUNCTION find_user FROM PUBLIC;
GRANT EXECUTE ON FUNCTION find_user TO supply_risk_app;
