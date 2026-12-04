CREATE TABLE IF NOT EXISTS self_development_state (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0,1)),
  next_run_at TEXT
);
INSERT OR IGNORE INTO self_development_state (id, enabled, next_run_at) VALUES (1, 1, NULL);
