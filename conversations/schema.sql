CREATE TABLE IF NOT EXISTS crm_sim_channel (
    tenant_id bigint PRIMARY KEY REFERENCES tenants(id),
    number text NOT NULL CHECK (number ~ '^[+][1-9][0-9]{7,14}$'),
    mode text NOT NULL CHECK (mode IN ('cloud','coexistencia')),
    state text NOT NULL CHECK (state IN ('pendente','sincronizando','ativo','desconectado')),
    sends integer NOT NULL DEFAULT 0 CHECK (sends BETWEEN 0 AND 500)
);
CREATE TABLE IF NOT EXISTS crm_sim_thread (
    tenant_id bigint NOT NULL REFERENCES tenants(id),
    phone text NOT NULL CHECK (phone ~ '^[+][1-9][0-9]{7,14}$'),
    consent boolean NOT NULL DEFAULT false,
    last_customer timestamptz,
    PRIMARY KEY (tenant_id,phone)
);
CREATE TABLE IF NOT EXISTS crm_sim_message (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL,
    phone text NOT NULL,
    kind text NOT NULL CHECK (kind IN ('cliente','aplicativo','envio','nota')),
    body text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (tenant_id,phone) REFERENCES crm_sim_thread(tenant_id,phone)
);
CREATE INDEX IF NOT EXISTS crm_sim_thread_timeline ON crm_sim_message(tenant_id,phone,id DESC);
CREATE TABLE IF NOT EXISTS crm_sim_template (
    tenant_id bigint NOT NULL REFERENCES tenants(id),
    name text NOT NULL,
    body text NOT NULL,
    PRIMARY KEY (tenant_id,name)
);
CREATE TABLE IF NOT EXISTS crm_sim_audit (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL,
    actor_id bigint NOT NULL,
    event text NOT NULL,
    evidence text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (tenant_id,actor_id) REFERENCES members(tenant_id,id)
);
