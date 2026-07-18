-- Stores every completed investigation. This is what backs the dashboard's
-- "reports archive" and "escalated to human" tab in Phase 7.

CREATE TABLE IF NOT EXISTS incident_reports (
    investigation_id        TEXT PRIMARY KEY,
    batch_id                 TEXT NOT NULL,
    severity                 TEXT,
    confidence_pct           INTEGER,
    decision                 TEXT,
    escalated_to_human       BOOLEAN DEFAULT FALSE,
    root_cause_narrative     TEXT,
    final_report             TEXT,
    exposure_inr             NUMERIC,
    affected_merchant_count  INTEGER,
    created_at                TIMESTAMP DEFAULT now(),
    reviewed                 BOOLEAN DEFAULT FALSE,
    reviewer_decision        TEXT,
    reviewer_note             TEXT,
    reviewed_at               TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_incident_escalated ON incident_reports(escalated_to_human, reviewed);
CREATE INDEX IF NOT EXISTS idx_incident_created ON incident_reports(created_at DESC);
