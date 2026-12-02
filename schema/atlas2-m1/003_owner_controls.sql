PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS control_state (
  key TEXT PRIMARY KEY,
  integer_value INTEGER NOT NULL CHECK(integer_value IN (0,1)),
  updated_at TEXT NOT NULL,
  updated_by TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS owner_control_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  request_id TEXT NOT NULL UNIQUE CHECK(length(request_id) >= 8 AND length(request_id) <= 128),
  action TEXT NOT NULL CHECK(action IN ('create','cancel','retry','pause','resume')),
  owner TEXT NOT NULL,
  target_id TEXT,
  run_id TEXT REFERENCES runs(id),
  work_order_id TEXT REFERENCES work_orders(id),
  idempotent INTEGER NOT NULL CHECK(idempotent IN (0,1)),
  details_json TEXT NOT NULL DEFAULT '{}',
  result_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS owner_control_events_created ON owner_control_events(created_at, id);
CREATE INDEX IF NOT EXISTS owner_control_events_run ON owner_control_events(run_id, id);
CREATE INDEX IF NOT EXISTS owner_control_events_order ON owner_control_events(work_order_id, id);

CREATE TRIGGER IF NOT EXISTS owner_control_events_append_only_update
BEFORE UPDATE ON owner_control_events BEGIN SELECT RAISE(ABORT, 'owner_control_events are append-only'); END;
CREATE TRIGGER IF NOT EXISTS owner_control_events_append_only_delete
BEFORE DELETE ON owner_control_events BEGIN SELECT RAISE(ABORT, 'owner_control_events are append-only'); END;
