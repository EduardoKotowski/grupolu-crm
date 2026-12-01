CREATE TABLE IF NOT EXISTS tenants (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL
);
CREATE TABLE IF NOT EXISTS members (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL REFERENCES tenants(id),
    email text UNIQUE NOT NULL,
    password_hash text NOT NULL,
    UNIQUE (tenant_id,id)
);
CREATE TABLE IF NOT EXISTS companies (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL REFERENCES tenants(id),
    name text NOT NULL,
    sector text NOT NULL,
    UNIQUE (tenant_id,id)
);
CREATE TABLE IF NOT EXISTS contacts (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL,
    company_id bigint NOT NULL,
    name text NOT NULL,
    email text NOT NULL,
    job_title text NOT NULL,
    FOREIGN KEY (tenant_id,company_id) REFERENCES companies(tenant_id,id)
);
CREATE TABLE IF NOT EXISTS deals (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL,
    company_id bigint NOT NULL,
    title text NOT NULL,
    amount numeric(14,2) NOT NULL CHECK (amount >= 0),
    source text NOT NULL,
    stage text NOT NULL DEFAULT 'new' CHECK (stage IN ('new','qualified','proposal','negotiation','won','lost')),
    UNIQUE (tenant_id,id),
    FOREIGN KEY (tenant_id,company_id) REFERENCES companies(tenant_id,id)
);
CREATE TABLE IF NOT EXISTS activities (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL,
    deal_id bigint NOT NULL,
    kind text NOT NULL CHECK (kind IN ('task','meeting','interaction','proposal')),
    title text NOT NULL,
    detail text NOT NULL DEFAULT '',
    scheduled_at timestamptz,
    done boolean NOT NULL DEFAULT false,
    rule_key text,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id,deal_id,rule_key),
    FOREIGN KEY (tenant_id,deal_id) REFERENCES deals(tenant_id,id)
);
CREATE TABLE IF NOT EXISTS audit_log (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL,
    actor_id bigint NOT NULL,
    event text NOT NULL,
    object_id bigint NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (tenant_id,actor_id) REFERENCES members(tenant_id,id)
);
CREATE INDEX IF NOT EXISTS contacts_company_idx ON contacts(tenant_id,company_id);
CREATE INDEX IF NOT EXISTS deals_company_idx ON deals(tenant_id,company_id);
CREATE INDEX IF NOT EXISTS activities_recent_idx ON activities(tenant_id,id DESC);
CREATE INDEX IF NOT EXISTS audit_recent_idx ON audit_log(tenant_id,id DESC);
