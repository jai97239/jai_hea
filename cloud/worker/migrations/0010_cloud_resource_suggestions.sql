CREATE TABLE IF NOT EXISTS cloud_resource_suggestions (
  id TEXT PRIMARY KEY,
  provider TEXT NOT NULL,
  service TEXT NOT NULL,
  category TEXT NOT NULL CHECK(category IN ('compute','storage','database','inference','hosting','network','backup','other')),
  pricing_model TEXT NOT NULL CHECK(pricing_model IN ('always_free','trial_credit','paid','unknown')),
  free_limit TEXT NOT NULL DEFAULT '',
  region TEXT NOT NULL DEFAULT '',
  billing_required INTEGER NOT NULL DEFAULT 0 CHECK(billing_required IN (0,1)),
  idle_policy TEXT NOT NULL DEFAULT '',
  portability TEXT NOT NULL DEFAULT '',
  source_url TEXT NOT NULL,
  notes TEXT NOT NULL DEFAULT '',
  research_summary TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')),
  created_at TEXT NOT NULL,
  reviewed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_cloud_resource_suggestions_status ON cloud_resource_suggestions(status,created_at DESC);
