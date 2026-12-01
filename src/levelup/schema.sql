CREATE SCHEMA IF NOT EXISTS levelup_v2;

CREATE TABLE IF NOT EXISTS levelup_v2.global_records (
    bucket text NOT NULL,
    id text NOT NULL,
    data jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (bucket, id)
);

CREATE TABLE IF NOT EXISTS levelup_v2.module_records (
    tenant_id text NOT NULL,
    module text NOT NULL,
    entity text NOT NULL,
    id text NOT NULL,
    data jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, module, entity, id)
);

CREATE INDEX IF NOT EXISTS levelup_v2_module_lookup
    ON levelup_v2.module_records (tenant_id, module, entity, updated_at DESC);
