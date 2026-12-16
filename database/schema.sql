-- Dhrubotara Diagnostics — Synthetic Lab Database Schema (SQLite)
-- Owner: Member A (Day 1 scaffold) -> Handed over to Member S (Day 2+)
-- All records stored in this database MUST be strictly synthetic.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS branches (
    branch_id    TEXT PRIMARY KEY,
    branch_name  TEXT NOT NULL,
    cert_cn      TEXT NOT NULL UNIQUE,
    city         TEXT NOT NULL,
    status       TEXT NOT NULL CHECK (status IN ('active', 'suspended', 'revoked')),
    created_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS patients (
    patient_id            TEXT PRIMARY KEY,
    full_name             TEXT NOT NULL,
    date_of_birth         TEXT NOT NULL,
    sex                   TEXT NOT NULL CHECK (sex IN ('F', 'M', 'X')),
    phone_synthetic       TEXT NOT NULL,
    email_synthetic       TEXT NOT NULL,
    registered_branch_id  TEXT REFERENCES branches(branch_id),
    created_at            TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

-- Note: patient_id is intentionally not a strict FK to patients so that
-- synthetic mTLS test uploads using ad-hoc SYN-* IDs succeed without requiring
-- prior patient registration, while pre-seeded patients remain queryable.
CREATE TABLE IF NOT EXISTS reports (
    report_id           TEXT PRIMARY KEY,
    patient_id          TEXT NOT NULL,
    branch_id           TEXT NOT NULL REFERENCES branches(branch_id),
    status              TEXT NOT NULL DEFAULT 'accepted' CHECK (status IN ('accepted', 'signed', 'published')),
    uploaded_at         TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    raw_payload_sha256  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS report_results (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id        TEXT NOT NULL REFERENCES reports(report_id) ON DELETE CASCADE,
    test_name        TEXT NOT NULL,
    result_value     TEXT NOT NULL,
    unit             TEXT NOT NULL,
    reference_range  TEXT
);

CREATE TABLE IF NOT EXISTS upload_audit_log (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp_utc    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    branch_identity  TEXT,
    report_id        TEXT,
    outcome          TEXT NOT NULL CHECK (outcome IN ('accepted', 'rejected')),
    http_status      INTEGER NOT NULL,
    reason           TEXT NOT NULL,
    remote_addr      TEXT
);

CREATE INDEX IF NOT EXISTS idx_reports_patient_id ON reports(patient_id);
CREATE INDEX IF NOT EXISTS idx_reports_branch_id ON reports(branch_id);
CREATE INDEX IF NOT EXISTS idx_report_results_report_id ON report_results(report_id);
CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON upload_audit_log(timestamp_utc);
