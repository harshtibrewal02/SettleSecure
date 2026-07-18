-- Settlement Sentinel: Postgres schema
-- Holds exact transactional facts. Relationship/pattern queries live in Neo4j instead.

CREATE TABLE IF NOT EXISTS merchants (
    merchant_id           TEXT PRIMARY KEY,
    merchant_name         TEXT NOT NULL,
    region                TEXT NOT NULL,
    settlement_bank_id    TEXT NOT NULL,
    terminal_id           TEXT NOT NULL,
    firmware_version      TEXT NOT NULL,
    onboarded_date        DATE,
    monthly_gtv_inr        NUMERIC,
    prior_incident_count  INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS transactions (
    txn_id           TEXT PRIMARY KEY,
    merchant_id      TEXT REFERENCES merchants(merchant_id),
    amount_inr       NUMERIC NOT NULL,
    payment_method   TEXT,
    gateway_status   TEXT,
    txn_timestamp    TIMESTAMP
);

CREATE TABLE IF NOT EXISTS settlements (
    batch_id                  TEXT PRIMARY KEY,
    bank_id                   TEXT NOT NULL,
    merchant_ids               TEXT,   -- semicolon-separated, exploded into settlement_merchants below
    txn_ids                    TEXT,   -- semicolon-separated
    expected_settlement_date  DATE,
    actual_settlement_date    DATE,
    status                     TEXT NOT NULL   -- 'MISSING' or 'SETTLED'
);

-- Exploded join table: one row per (batch, merchant) pair, makes exposure queries trivial
CREATE TABLE IF NOT EXISTS settlement_merchants (
    batch_id      TEXT REFERENCES settlements(batch_id),
    merchant_id   TEXT REFERENCES merchants(merchant_id),
    PRIMARY KEY (batch_id, merchant_id)
);

CREATE TABLE IF NOT EXISTS past_incidents (
    incident_id             TEXT PRIMARY KEY,
    root_cause              TEXT,
    bank_id                 TEXT,
    firmware_version        TEXT,
    region                  TEXT,
    resolved                BOOLEAN,
    resolution_time_hours   NUMERIC,
    incident_date           DATE
);

CREATE INDEX IF NOT EXISTS idx_txn_merchant ON transactions(merchant_id);
CREATE INDEX IF NOT EXISTS idx_settlement_bank ON settlements(bank_id);
CREATE INDEX IF NOT EXISTS idx_incident_pattern ON past_incidents(bank_id, firmware_version, region);
