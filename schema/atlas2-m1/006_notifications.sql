PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS notification_policies (
  event_type TEXT NOT NULL PRIMARY KEY,
  enabled INTEGER NOT NULL CHECK(enabled IN (0,1)),
  channels_json TEXT NOT NULL,
  min_interval_seconds INTEGER NOT NULL CHECK(min_interval_seconds >= 0),
  updated_at TEXT NOT NULL,
  updated_by TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notification_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  request_id TEXT NOT NULL UNIQUE,
  action TEXT NOT NULL CHECK(action IN ('updated')),
  owner TEXT NOT NULL,
  event_type TEXT NOT NULL,
  enabled INTEGER NOT NULL CHECK(enabled IN (0,1)),
  channels_json TEXT NOT NULL,
  min_interval_seconds INTEGER NOT NULL CHECK(min_interval_seconds >= 0),
  idempotent INTEGER NOT NULL DEFAULT 0 CHECK(idempotent IN (0,1)),
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS notification_events_type ON notification_events(event_type, id);

CREATE TABLE IF NOT EXISTS notification_state (
  event_type TEXT NOT NULL PRIMARY KEY,
  last_sent_at TEXT,
  last_summary TEXT NOT NULL DEFAULT '',
  suppressed_count INTEGER NOT NULL DEFAULT 0 CHECK(suppressed_count >= 0)
);

CREATE TABLE IF NOT EXISTS notifications (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  event_type TEXT NOT NULL,
  summary TEXT NOT NULL,
  channel TEXT NOT NULL,
  outcome TEXT NOT NULL CHECK(outcome IN ('sent','failed','suppressed','quiet-hours','disabled','rate-limited')),
  detail_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS notifications_type_created ON notifications(event_type, created_at, id);
CREATE INDEX IF NOT EXISTS notifications_channel ON notifications(channel, id);

CREATE TABLE IF NOT EXISTS notification_channels (
  name TEXT NOT NULL PRIMARY KEY,
  kind TEXT NOT NULL CHECK(kind IN ('desktop','hermes-whatsapp')),
  target TEXT NOT NULL DEFAULT '',
  enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)),
  updated_at TEXT NOT NULL,
  updated_by TEXT NOT NULL
);
INSERT OR IGNORE INTO notification_channels(name,kind,target,enabled,updated_at,updated_by) VALUES
  ('desktop','desktop','',1,'2026-12-02T00:00:00+00:00','gateway-owner'),
  ('hermes-whatsapp','hermes-whatsapp','whatsapp:Angus',1,'2026-12-02T00:00:00+00:00','gateway-owner');

CREATE TRIGGER IF NOT EXISTS notifications_append_only_update
BEFORE UPDATE ON notifications BEGIN SELECT RAISE(ABORT, 'notifications are append-only'); END;
CREATE TRIGGER IF NOT EXISTS notifications_append_only_delete
BEFORE DELETE ON notifications BEGIN SELECT RAISE(ABORT, 'notifications are append-only'); END;
CREATE TRIGGER IF NOT EXISTS notification_events_append_only_update
BEFORE UPDATE ON notification_events BEGIN SELECT RAISE(ABORT, 'notification_events are append-only'); END;
CREATE TRIGGER IF NOT EXISTS notification_events_append_only_delete
BEFORE DELETE ON notification_events BEGIN SELECT RAISE(ABORT, 'notification_events are append-only'); END;
