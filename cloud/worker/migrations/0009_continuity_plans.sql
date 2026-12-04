CREATE TABLE IF NOT EXISTS continuity_plans (
  id TEXT PRIMARY KEY,
  objective TEXT NOT NULL,
  resource_ids TEXT NOT NULL,
  plan_json TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_continuity_plans_created ON continuity_plans(created_at DESC);
