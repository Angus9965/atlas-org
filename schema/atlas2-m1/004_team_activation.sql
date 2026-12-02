PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS team_activations (
  id TEXT PRIMARY KEY,
  request_id TEXT NOT NULL UNIQUE,
  template_id TEXT NOT NULL,
  sandbox_repo TEXT NOT NULL,
  owner TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('draft','running','blocked','verification','completed','failed','cancelled')),
  revision INTEGER NOT NULL CHECK(revision >= 1),
  max_revisions INTEGER NOT NULL CHECK(max_revisions BETWEEN 1 AND 3),
  next_work_order_id TEXT REFERENCES work_orders(id),
  base_branch TEXT,
  details_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  completed_at TEXT
);
CREATE INDEX IF NOT EXISTS team_activations_status ON team_activations(status, updated_at);

CREATE TABLE IF NOT EXISTS team_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  event_key TEXT NOT NULL UNIQUE,
  activation_id TEXT NOT NULL REFERENCES team_activations(id),
  event_type TEXT NOT NULL,
  actor TEXT NOT NULL,
  work_order_id TEXT REFERENCES work_orders(id),
  run_id TEXT REFERENCES runs(id),
  branch_name TEXT,
  commit_sha TEXT,
  verdict TEXT,
  details_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS team_events_activation ON team_events(activation_id, id);
CREATE INDEX IF NOT EXISTS team_events_run ON team_events(run_id, id);

CREATE TABLE IF NOT EXISTS routing_decisions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  activation_id TEXT NOT NULL REFERENCES team_activations(id),
  run_id TEXT NOT NULL UNIQUE REFERENCES runs(id),
  work_order_id TEXT NOT NULL REFERENCES work_orders(id),
  member_id TEXT NOT NULL,
  route_id TEXT NOT NULL,
  gateway TEXT NOT NULL,
  provider TEXT NOT NULL,
  model TEXT NOT NULL,
  harness TEXT NOT NULL,
  fallback_executed INTEGER NOT NULL DEFAULT 0 CHECK(fallback_executed = 0),
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS routing_decisions_activation ON routing_decisions(activation_id, id);

CREATE TRIGGER IF NOT EXISTS team_events_append_only_update
BEFORE UPDATE ON team_events BEGIN SELECT RAISE(ABORT, 'team_events are append-only'); END;
CREATE TRIGGER IF NOT EXISTS team_events_append_only_delete
BEFORE DELETE ON team_events BEGIN SELECT RAISE(ABORT, 'team_events are append-only'); END;
CREATE TRIGGER IF NOT EXISTS routing_decisions_append_only_update
BEFORE UPDATE ON routing_decisions BEGIN SELECT RAISE(ABORT, 'routing_decisions are append-only'); END;
CREATE TRIGGER IF NOT EXISTS routing_decisions_append_only_delete
BEFORE DELETE ON routing_decisions BEGIN SELECT RAISE(ABORT, 'routing_decisions are append-only'); END;
