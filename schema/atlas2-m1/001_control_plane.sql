PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_migrations (
  version TEXT PRIMARY KEY,
  checksum TEXT NOT NULL CHECK(length(checksum) = 64),
  applied_at TEXT NOT NULL,
  history_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS projects (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  repository_workspace TEXT NOT NULL,
  status TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS objectives (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id),
  owner_objective TEXT NOT NULL,
  desired_outcome TEXT NOT NULL,
  scope TEXT NOT NULL,
  authority TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('draft','awaiting_approval','ready','running','waiting','blocked','verification','completed','failed','cancelled')),
  current_stage TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS work_orders (
  id TEXT PRIMARY KEY,
  objective_id TEXT REFERENCES objectives(id),
  title TEXT NOT NULL,
  problem TEXT NOT NULL,
  target_classification TEXT NOT NULL CHECK(target_classification IN ('atlas-local','disposable-synthetic','real-application','frozen-real-application')),
  action_class TEXT NOT NULL CHECK(action_class IN ('routine-local','external','production','spending','credential','destructive')),
  owner TEXT NOT NULL,
  worker TEXT NOT NULL,
  workspace TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('implementer','tester','reviewer')),
  status TEXT NOT NULL CHECK(status IN ('draft','awaiting_approval','ready','running','waiting','blocked','verification','completed','failed','cancelled')),
  owner_approved INTEGER NOT NULL DEFAULT 0 CHECK(owner_approved IN (0,1)),
  acceptance_tests_json TEXT NOT NULL,
  required_evidence_json TEXT NOT NULL,
  rollback TEXT NOT NULL,
  stop_conditions_json TEXT NOT NULL,
  registered_at TEXT NOT NULL,
  started_at TEXT,
  completed_at TEXT,
  metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS work_order_dependencies (
  work_order_id TEXT NOT NULL REFERENCES work_orders(id) ON DELETE CASCADE,
  dependency_id TEXT NOT NULL REFERENCES work_orders(id),
  PRIMARY KEY(work_order_id, dependency_id),
  CHECK(work_order_id <> dependency_id)
);

CREATE TABLE IF NOT EXISTS work_order_owned_paths (
  work_order_id TEXT NOT NULL REFERENCES work_orders(id) ON DELETE CASCADE,
  normalized_path TEXT NOT NULL,
  PRIMARY KEY(work_order_id, normalized_path),
  CHECK(normalized_path <> '' AND normalized_path NOT LIKE '%..%' AND normalized_path NOT LIKE '%:%' AND normalized_path NOT LIKE '/%' AND normalized_path NOT LIKE '\\%')
);

CREATE TABLE IF NOT EXISTS teams (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL UNIQUE,
  template_json TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS runs (
  id TEXT PRIMARY KEY,
  work_order_id TEXT NOT NULL REFERENCES work_orders(id),
  attempt_number INTEGER NOT NULL CHECK(attempt_number > 0),
  worker TEXT NOT NULL,
  harness TEXT NOT NULL,
  runtime_identity TEXT,
  status TEXT NOT NULL CHECK(status IN ('draft','awaiting_approval','ready','running','waiting','blocked','verification','completed','failed','cancelled')),
  heartbeat_at TEXT,
  started_at TEXT,
  ended_at TEXT,
  failure_category TEXT,
  resume_metadata_json TEXT NOT NULL DEFAULT '{}',
  UNIQUE(work_order_id, attempt_number)
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active_run_per_order ON runs(work_order_id)
  WHERE status IN ('running','waiting','verification');
CREATE INDEX IF NOT EXISTS runs_order_status ON runs(work_order_id, status);

CREATE TABLE IF NOT EXISTS run_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id TEXT NOT NULL REFERENCES runs(id),
  event_type TEXT NOT NULL,
  message TEXT NOT NULL,
  actor TEXT NOT NULL,
  timestamp TEXT NOT NULL,
  details_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS run_events_run_id ON run_events(run_id, id);

CREATE TABLE IF NOT EXISTS artifacts (
  id TEXT PRIMARY KEY,
  absolute_path TEXT NOT NULL,
  sha256 TEXT NOT NULL CHECK(length(sha256) = 64),
  byte_count INTEGER NOT NULL CHECK(byte_count > 0),
  producer TEXT NOT NULL,
  artifact_type TEXT NOT NULL,
  verification_state TEXT NOT NULL,
  created_at TEXT NOT NULL,
  verified_at TEXT,
  metadata_json TEXT NOT NULL DEFAULT '{}',
  UNIQUE(absolute_path, producer, artifact_type)
);
CREATE INDEX IF NOT EXISTS artifacts_producer ON artifacts(producer, artifact_type);

CREATE TABLE IF NOT EXISTS approvals (
  id TEXT PRIMARY KEY,
  exact_action TEXT NOT NULL,
  scope TEXT NOT NULL,
  target TEXT NOT NULL,
  risk TEXT NOT NULL,
  requester TEXT NOT NULL,
  status TEXT NOT NULL,
  owner_response TEXT,
  response_at TEXT,
  expires_at TEXT,
  created_at TEXT NOT NULL,
  metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS reviews (
  id TEXT PRIMARY KEY,
  target_type TEXT NOT NULL,
  target_id TEXT NOT NULL,
  reviewer_identity TEXT NOT NULL,
  independence_json TEXT NOT NULL,
  verdict TEXT NOT NULL,
  findings_json TEXT NOT NULL DEFAULT '[]',
  artifact_evidence_json TEXT NOT NULL DEFAULT '[]',
  previous_review_id TEXT REFERENCES reviews(id),
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cost_records (
  id TEXT PRIMARY KEY,
  run_id TEXT REFERENCES runs(id),
  model TEXT,
  provider TEXT,
  prompt_tokens INTEGER CHECK(prompt_tokens IS NULL OR prompt_tokens >= 0),
  completion_tokens INTEGER CHECK(completion_tokens IS NULL OR completion_tokens >= 0),
  reasoning_tokens INTEGER CHECK(reasoning_tokens IS NULL OR reasoning_tokens >= 0),
  cached_tokens INTEGER CHECK(cached_tokens IS NULL OR cached_tokens >= 0),
  latency_ms REAL CHECK(latency_ms IS NULL OR latency_ms >= 0),
  retry_count INTEGER CHECK(retry_count IS NULL OR retry_count >= 0),
  fallback_count INTEGER CHECK(fallback_count IS NULL OR fallback_count >= 0),
  reported_cost REAL,
  completeness_caveat TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lessons (
  id TEXT PRIMARY KEY,
  verification_status TEXT NOT NULL,
  supporting_artifacts_json TEXT NOT NULL,
  summary TEXT NOT NULL,
  reusable_procedure_link TEXT,
  provenance_json TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  actor TEXT NOT NULL,
  action TEXT NOT NULL,
  target TEXT NOT NULL,
  timestamp TEXT NOT NULL,
  reason TEXT NOT NULL,
  details_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS audit_events_target ON audit_events(target, id);

CREATE TRIGGER IF NOT EXISTS run_events_append_only_update
BEFORE UPDATE ON run_events BEGIN SELECT RAISE(ABORT, 'run_events are append-only'); END;
CREATE TRIGGER IF NOT EXISTS run_events_append_only_delete
BEFORE DELETE ON run_events BEGIN SELECT RAISE(ABORT, 'run_events are append-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_events_append_only_update
BEFORE UPDATE ON audit_events BEGIN SELECT RAISE(ABORT, 'audit_events are append-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_events_append_only_delete
BEFORE DELETE ON audit_events BEGIN SELECT RAISE(ABORT, 'audit_events are append-only'); END;
