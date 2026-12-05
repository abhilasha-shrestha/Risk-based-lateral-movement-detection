-- =====================================================================
-- Phase 5 — dashboard security tables (additive only).
-- Nothing here alters the detection tables in 01-04; it adds the
-- analyst accounts, the triage record and the append-only audit log.
--
-- Runs automatically on a fresh volume (docker-entrypoint-initdb.d).
-- On an existing database apply it with:  python dashboard/migrate.py
-- Idempotent: safe to run again.
-- =====================================================================

-- ---------------------------------------------------------------------
-- ANALYST — who may sign in to the dashboard.
-- Layer-3 validation: username pattern, role whitelist, bcrypt-only hash.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analyst (
    analyst_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username         VARCHAR(32)  NOT NULL UNIQUE
                     CHECK (username ~ '^[a-z0-9_]{3,32}$'),
    password_hash    VARCHAR(100) NOT NULL
                     CHECK (password_hash LIKE '$2b$%'),        -- never plaintext
    role             VARCHAR(10)  NOT NULL DEFAULT 'analyst'
                     CHECK (role IN ('admin','analyst','viewer')),
    failed_attempts  INTEGER      NOT NULL DEFAULT 0 CHECK (failed_attempts >= 0),
    locked           BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at       TIMESTAMP    NOT NULL DEFAULT now(),
    last_login       TIMESTAMP
);

-- ---------------------------------------------------------------------
-- ALERT_TRIAGE — an analyst's decision on an alert (history kept).
-- ON DELETE RESTRICT on analyst: an analyst with decisions on record
-- cannot be deleted, so the history is never orphaned.
-- Note: detect/score.py truncates ALERT ... CASCADE on a full rescore,
-- which also clears triage (the alert ids are re-issued at that point).
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS alert_triage (
    triage_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    alert_id     BIGINT      NOT NULL REFERENCES alert(alert_id) ON DELETE CASCADE,
    analyst_id   BIGINT      NOT NULL REFERENCES analyst(analyst_id) ON DELETE RESTRICT,
    status       VARCHAR(20) NOT NULL
                 CHECK (status IN ('open','investigating','false_positive','confirmed')),
    notes        TEXT        CHECK (notes IS NULL OR char_length(notes) <= 1000),
    created_at   TIMESTAMP   NOT NULL DEFAULT now(),
    -- a verdict must be justified
    CONSTRAINT triage_verdict_needs_notes CHECK (
        status NOT IN ('false_positive','confirmed')
        OR char_length(btrim(COALESCE(notes,''))) > 0)
);
CREATE INDEX IF NOT EXISTS ix_triage_alert ON alert_triage (alert_id, created_at DESC);

-- ---------------------------------------------------------------------
-- AUDIT_LOG — every security-relevant action. Append-only.
-- username is plain text (not a FK) so failed sign-ins for unknown
-- names are recorded too, and alert_id is plain BIGINT so a rescore
-- (which truncates ALERT) never wipes the audit trail.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS audit_log (
    audit_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ts         TIMESTAMP   NOT NULL DEFAULT now(),
    username   VARCHAR(64) NOT NULL,
    action     VARCHAR(30) NOT NULL CHECK (action IN (
                 'login_ok','login_fail','login_locked','logout','session_timeout',
                 'reconstruct','graph_replay','triage','download',
                 'analyst_create','analyst_unlock','analyst_lock',
                 'maintenance','maintenance_denied','access_denied')),
    alert_id   BIGINT,
    detail     TEXT
);
CREATE INDEX IF NOT EXISTS ix_audit_ts ON audit_log (ts DESC);

CREATE OR REPLACE FUNCTION audit_log_append_only() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'audit_log is append-only (% blocked)', TG_OP
        USING ERRCODE = 'insufficient_privilege';
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_audit_no_update ON audit_log;
CREATE TRIGGER trg_audit_no_update
    BEFORE UPDATE OR DELETE ON audit_log
    FOR EACH ROW EXECUTE FUNCTION audit_log_append_only();

DROP TRIGGER IF EXISTS trg_audit_no_truncate ON audit_log;
CREATE TRIGGER trg_audit_no_truncate
    BEFORE TRUNCATE ON audit_log
    FOR EACH STATEMENT EXECUTE FUNCTION audit_log_append_only();
