CREATE TABLE IF NOT EXISTS cloud_resources (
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
  verified_at TEXT NOT NULL,
  notes TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_cloud_resources_provider ON cloud_resources(provider);
CREATE INDEX IF NOT EXISTS idx_cloud_resources_verified ON cloud_resources(verified_at DESC);
