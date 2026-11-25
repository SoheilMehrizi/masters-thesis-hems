CREATE SCHEMA IF NOT EXISTS hems_runtime;
CREATE TABLE IF NOT EXISTS hems_runtime.runs (
    id text PRIMARY KEY,
    request_key text NOT NULL UNIQUE,
    manifest jsonb NOT NULL,
    state text NOT NULL CHECK (state IN ('queued','running','completed','failed','cancelled')),
    attempt text,
    lease_until timestamptz,
    result jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE hems_runtime.runs ADD COLUMN IF NOT EXISTS approved boolean NOT NULL DEFAULT false;
ALTER TABLE hems_runtime.runs DROP CONSTRAINT IF EXISTS runs_state_check;
ALTER TABLE hems_runtime.runs ADD CONSTRAINT runs_state_check
    CHECK (state IN ('queued','running','awaiting_approval','completed','failed','cancelled'));

CREATE OR REPLACE FUNCTION hems_runtime.preserve_manifest() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.manifest IS DISTINCT FROM OLD.manifest OR NEW.request_key IS DISTINCT FROM OLD.request_key
        OR NEW.id IS DISTINCT FROM OLD.id OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
        RAISE EXCEPTION 'run manifest and identity are immutable';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS immutable_manifest ON hems_runtime.runs;
CREATE TRIGGER immutable_manifest BEFORE UPDATE ON hems_runtime.runs
FOR EACH ROW EXECUTE FUNCTION hems_runtime.preserve_manifest();
