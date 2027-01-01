-- Every business table is keyed by tenant, so two companies can use the
-- same supplier ID without sharing a row.

CREATE TABLE tenants (
    id   text PRIMARY KEY,
    name text NOT NULL
);

CREATE TABLE users (
    email         text PRIMARY KEY CHECK (email = lower(email)),
    tenant_id     text NOT NULL REFERENCES tenants,
    role          text NOT NULL,
    password_hash text NOT NULL
);

CREATE TABLE suppliers (
    tenant_id text NOT NULL REFERENCES tenants,
    id        text NOT NULL,
    name      text NOT NULL,
    city      text NOT NULL,
    country   text NOT NULL,
    latitude  double precision NOT NULL CHECK (latitude BETWEEN -90 AND 90),
    longitude double precision NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE components (
    tenant_id text NOT NULL REFERENCES tenants,
    id        text NOT NULL,
    name      text NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE supplier_parts (
    tenant_id    text NOT NULL,
    id           text NOT NULL,
    supplier_id  text NOT NULL,
    component_id text NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, supplier_id) REFERENCES suppliers,
    FOREIGN KEY (tenant_id, component_id) REFERENCES components
);

CREATE TABLE supplier_prices (
    tenant_id        text NOT NULL,
    supplier_part_id text NOT NULL,
    unit_price       numeric(12, 2) NOT NULL CHECK (unit_price > 0),
    currency         char(3) NOT NULL,
    PRIMARY KEY (tenant_id, supplier_part_id),
    FOREIGN KEY (tenant_id, supplier_part_id) REFERENCES supplier_parts
);

CREATE TABLE products (
    tenant_id text NOT NULL REFERENCES tenants,
    id        text NOT NULL,
    name      text NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE bom_lines (
    tenant_id    text NOT NULL,
    product_id   text NOT NULL,
    component_id text NOT NULL,
    quantity     integer NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (tenant_id, product_id, component_id),
    FOREIGN KEY (tenant_id, product_id) REFERENCES products,
    FOREIGN KEY (tenant_id, component_id) REFERENCES components
);

CREATE TABLE stock_levels (
    tenant_id    text NOT NULL,
    component_id text NOT NULL,
    warehouse    text NOT NULL,
    usable_units integer NOT NULL CHECK (usable_units >= 0),
    daily_usage  integer NOT NULL CHECK (daily_usage > 0),
    PRIMARY KEY (tenant_id, component_id, warehouse),
    FOREIGN KEY (tenant_id, component_id) REFERENCES components
);

CREATE TABLE purchase_orders (
    tenant_id        text NOT NULL,
    id               text NOT NULL,
    supplier_part_id text NOT NULL,
    units            integer NOT NULL CHECK (units > 0),
    due_date         date NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, supplier_part_id) REFERENCES supplier_parts
);

CREATE TABLE customer_orders (
    tenant_id     text NOT NULL,
    id            text NOT NULL,
    customer_name text NOT NULL,
    product_id    text NOT NULL,
    units         integer NOT NULL CHECK (units > 0),
    due_date      date NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, product_id) REFERENCES products
);

CREATE TABLE shipments (
    tenant_id        text NOT NULL,
    id               text NOT NULL,
    supplier_part_id text NOT NULL,
    units            integer NOT NULL CHECK (units > 0),
    origin_port      text NOT NULL,
    status           text NOT NULL CHECK (status IN ('held', 'in_transit')),
    transit_days     integer NOT NULL CHECK (transit_days > 0),
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, supplier_part_id) REFERENCES supplier_parts
);

-- reference is a shipment ID or a supplier part code.
CREATE TABLE freight_options (
    tenant_id    text NOT NULL REFERENCES tenants,
    id           text NOT NULL,
    reference    text NOT NULL,
    method       text NOT NULL,
    via          text NOT NULL,
    transit_days integer NOT NULL CHECK (transit_days > 0),
    cost_usd     integer NOT NULL CHECK (cost_usd >= 0),
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE documents (
    tenant_id   text NOT NULL REFERENCES tenants,
    id          text NOT NULL,
    title       text NOT NULL,
    category    text NOT NULL,
    label       text NOT NULL,
    supplier_id text,
    issued_on   date NOT NULL,
    file_name   text NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, supplier_id) REFERENCES suppliers
);

-- One searchable piece of a document section, with its own label.
CREATE TABLE chunks (
    tenant_id   text NOT NULL,
    document_id text NOT NULL,
    position    integer NOT NULL,
    title       text NOT NULL,
    section     text NOT NULL,
    content     text NOT NULL,
    label       text NOT NULL,
    rule_label  text,
    embedding   vector(384) NOT NULL,
    search      tsvector GENERATED ALWAYS AS (
        to_tsvector('english', title || ' ' || section || ' ' || content)
    ) STORED,
    PRIMARY KEY (tenant_id, document_id, position),
    FOREIGN KEY (tenant_id, document_id) REFERENCES documents ON DELETE CASCADE
);

CREATE INDEX chunks_search ON chunks USING gin (search);

CREATE TABLE audit_log (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT now(),
    tenant_id  text NOT NULL,
    user_email text NOT NULL,
    role       text NOT NULL,
    action     text NOT NULL,
    detail     jsonb NOT NULL
);

-- One request to a language model, for cost and latency reporting.
CREATE TABLE llm_calls (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at    timestamptz NOT NULL DEFAULT now(),
    tenant_id     text NOT NULL,
    purpose       text NOT NULL,
    model         text NOT NULL,
    input_tokens  integer NOT NULL,
    output_tokens integer NOT NULL,
    latency_ms    integer NOT NULL,
    waited_ms     integer NOT NULL,
    cached        boolean NOT NULL
);
