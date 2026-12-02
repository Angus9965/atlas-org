PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS team_route_policies (
  template_id TEXT NOT NULL,
  member_id TEXT NOT NULL,
  chain_json TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  updated_by TEXT NOT NULL,
  PRIMARY KEY(template_id, member_id)
);

CREATE TABLE IF NOT EXISTS route_policy_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  request_id TEXT NOT NULL UNIQUE,
  action TEXT NOT NULL CHECK(action IN ('updated')),
  owner TEXT NOT NULL,
  template_id TEXT NOT NULL,
  member_id TEXT NOT NULL,
  chain_json TEXT NOT NULL,
  idempotent INTEGER NOT NULL DEFAULT 0 CHECK(idempotent IN (0,1)),
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS route_policy_events_template ON route_policy_events(template_id, member_id, id);

CREATE TABLE IF NOT EXISTS owner_control_events_005 (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  request_id TEXT NOT NULL UNIQUE CHECK(length(request_id) >= 8 AND length(request_id) <= 128),
  action TEXT NOT NULL CHECK(action IN ('create','cancel','retry','pause','resume','route-policy')),
  owner TEXT NOT NULL,
  target_id TEXT,
  run_id TEXT REFERENCES runs(id),
  work_order_id TEXT REFERENCES work_orders(id),
  idempotent INTEGER NOT NULL CHECK(idempotent IN (0,1)),
  details_json TEXT NOT NULL DEFAULT '{}',
  result_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
INSERT INTO owner_control_events_005 SELECT id,request_id,action,owner,target_id,run_id,work_order_id,idempotent,details_json,result_json,created_at FROM owner_control_events;
DROP TABLE owner_control_events;
ALTER TABLE owner_control_events_005 RENAME TO owner_control_events;
CREATE INDEX IF NOT EXISTS owner_control_events_created ON owner_control_events(created_at, id);
CREATE INDEX IF NOT EXISTS owner_control_events_run ON owner_control_events(run_id, id);
CREATE INDEX IF NOT EXISTS owner_control_events_order ON owner_control_events(work_order_id, id);
CREATE TRIGGER IF NOT EXISTS owner_control_events_append_only_update
BEFORE UPDATE ON owner_control_events BEGIN SELECT RAISE(ABORT, 'owner_control_events are append-only'); END;
CREATE TRIGGER IF NOT EXISTS owner_control_events_append_only_delete
BEFORE DELETE ON owner_control_events BEGIN SELECT RAISE(ABORT, 'owner_control_events are append-only'); END;

CREATE TABLE IF NOT EXISTS provider_fallbacks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  activation_id TEXT NOT NULL REFERENCES team_activations(id),
  run_id TEXT NOT NULL UNIQUE REFERENCES runs(id),
  previous_run_id TEXT NOT NULL UNIQUE REFERENCES runs(id),
  from_route_id TEXT NOT NULL,
  to_route_id TEXT NOT NULL,
  fallback_index INTEGER NOT NULL CHECK(fallback_index > 0),
  reason TEXT NOT NULL,
  injected INTEGER NOT NULL CHECK(injected IN (0,1)),
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS provider_fallbacks_activation ON provider_fallbacks(activation_id, id);

CREATE TABLE IF NOT EXISTS routing_decisions_new (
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
  fallback_executed INTEGER NOT NULL DEFAULT 0 CHECK(fallback_executed IN (0,1)),
  fallback_of_run_id TEXT REFERENCES runs(id),
  fallback_index INTEGER NOT NULL DEFAULT 0 CHECK(fallback_index >= 0),
  fallback_reason TEXT,
  injected_failure INTEGER NOT NULL DEFAULT 0 CHECK(injected_failure IN (0,1)),
  created_at TEXT NOT NULL
);
INSERT INTO routing_decisions_new(
  id,activation_id,run_id,work_order_id,member_id,route_id,gateway,provider,model,harness,fallback_executed,fallback_of_run_id,fallback_index,fallback_reason,injected_failure,created_at
)
SELECT id,activation_id,run_id,work_order_id,member_id,route_id,gateway,provider,model,harness,fallback_executed,NULL,0,NULL,0,created_at FROM routing_decisions;
DROP TABLE routing_decisions;
ALTER TABLE routing_decisions_new RENAME TO routing_decisions;
CREATE INDEX IF NOT EXISTS routing_decisions_activation ON routing_decisions(activation_id, id);
CREATE INDEX IF NOT EXISTS routing_decisions_fallback_parent ON routing_decisions(fallback_of_run_id, id);

CREATE TRIGGER IF NOT EXISTS routing_decisions_append_only_update
BEFORE UPDATE ON routing_decisions BEGIN SELECT RAISE(ABORT, 'routing_decisions are append-only'); END;
CREATE TRIGGER IF NOT EXISTS routing_decisions_append_only_delete
BEFORE DELETE ON routing_decisions BEGIN SELECT RAISE(ABORT, 'routing_decisions are append-only'); END;
CREATE TRIGGER IF NOT EXISTS provider_fallbacks_append_only_update
BEFORE UPDATE ON provider_fallbacks BEGIN SELECT RAISE(ABORT, 'provider_fallbacks are append-only'); END;
CREATE TRIGGER IF NOT EXISTS provider_fallbacks_append_only_delete
BEFORE DELETE ON provider_fallbacks BEGIN SELECT RAISE(ABORT, 'provider_fallbacks are append-only'); END;
CREATE TRIGGER IF NOT EXISTS route_policy_events_append_only_update
BEFORE UPDATE ON route_policy_events BEGIN SELECT RAISE(ABORT, 'route_policy_events are append-only'); END;
CREATE TRIGGER IF NOT EXISTS route_policy_events_append_only_delete
BEFORE DELETE ON route_policy_events BEGIN SELECT RAISE(ABORT, 'route_policy_events are append-only'); END;
