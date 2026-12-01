PRAGMA foreign_keys = ON;

ALTER TABLE runs ADD COLUMN lease_expires_at TEXT;
ALTER TABLE runs ADD COLUMN claimed_at TEXT;
ALTER TABLE runs ADD COLUMN retry_of_run_id TEXT REFERENCES runs(id);
ALTER TABLE runs ADD COLUMN cancellation_reason TEXT;
ALTER TABLE runs ADD COLUMN max_attempts INTEGER NOT NULL DEFAULT 3 CHECK(max_attempts >= 1);

CREATE INDEX IF NOT EXISTS runs_lease_expiry ON runs(lease_expires_at, status);
CREATE INDEX IF NOT EXISTS runs_retry_link ON runs(retry_of_run_id);
