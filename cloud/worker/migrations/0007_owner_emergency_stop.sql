CREATE TABLE IF NOT EXISTS system_control (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0,1)),
  changed_at TEXT NOT NULL,
  changed_by TEXT NOT NULL,
  reason TEXT NOT NULL DEFAULT ''
);
INSERT OR IGNORE INTO system_control(id,enabled,changed_at,changed_by,reason)
VALUES(1,1,strftime('%Y-%m-%dT%H:%M:%fZ','now'),'migration','Initial owner-controlled state');
