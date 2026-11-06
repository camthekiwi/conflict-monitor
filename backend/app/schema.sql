-- ARGUS-9 schema (Postgres + TimescaleDB).
-- Safe to run repeatedly.

CREATE EXTENSION IF NOT EXISTS timescaledb;

CREATE TABLE IF NOT EXISTS entities (
    code             TEXT PRIMARY KEY,
    name             TEXT NOT NULL,
    latitude         DOUBLE PRECISION NOT NULL,
    longitude        DOUBLE PRECISION NOT NULL,
    structural_prior DOUBLE PRECISION NOT NULL
);

CREATE TABLE IF NOT EXISTS indicators (
    id              TEXT PRIMARY KEY,
    domain          TEXT NOT NULL,
    label           TEXT NOT NULL,
    unit            TEXT NOT NULL,
    source          TEXT NOT NULL,
    direction       SMALLINT NOT NULL DEFAULT 1,
    refresh_seconds INTEGER NOT NULL DEFAULT 900,
    is_live         BOOLEAN NOT NULL DEFAULT FALSE,
    last_ingest_at  TIMESTAMPTZ
);

-- Raw per-indicator, per-entity time series.
CREATE TABLE IF NOT EXISTS telemetry (
    time         TIMESTAMPTZ NOT NULL,
    entity_code  TEXT NOT NULL,
    indicator_id TEXT NOT NULL,
    raw_value    DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (time, entity_code, indicator_id)
);
SELECT create_hypertable('telemetry', 'time', if_not_exists => TRUE);
CREATE INDEX IF NOT EXISTS telemetry_lookup_idx
    ON telemetry (entity_code, indicator_id, time DESC);

-- Derived composite scores.
CREATE TABLE IF NOT EXISTS composite_scores (
    time              TIMESTAMPTZ NOT NULL,
    entity_code       TEXT NOT NULL,
    score             DOUBLE PRECISION NOT NULL,
    fast_layer        DOUBLE PRECISION,
    structural_prior  DOUBLE PRECISION NOT NULL,
    cluster_multiplier DOUBLE PRECISION NOT NULL DEFAULT 1.0,
    data_completeness DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    PRIMARY KEY (time, entity_code)
);
SELECT create_hypertable('composite_scores', 'time', if_not_exists => TRUE);
CREATE INDEX IF NOT EXISTS composite_lookup_idx
    ON composite_scores (entity_code, time DESC);

CREATE TABLE IF NOT EXISTS logs (
    time      TIMESTAMPTZ NOT NULL DEFAULT now(),
    domain_id TEXT NOT NULL,
    message   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS logs_time_idx ON logs (time DESC);

CREATE TABLE IF NOT EXISTS briefs (
    id              TEXT PRIMARY KEY,
    time            TIMESTAMPTZ NOT NULL DEFAULT now(),
    tag             TEXT NOT NULL,
    headline        TEXT NOT NULL,
    body            TEXT NOT NULL,
    ref_sector_code TEXT NOT NULL,
    composite_score DOUBLE PRECISION NOT NULL
);
CREATE INDEX IF NOT EXISTS briefs_time_idx ON briefs (time DESC);

-- Retention: drop raw telemetry older than 120 days (baselines only look back 30).
SELECT add_retention_policy('telemetry', INTERVAL '120 days', if_not_exists => TRUE);
SELECT add_retention_policy('composite_scores', INTERVAL '120 days', if_not_exists => TRUE);
