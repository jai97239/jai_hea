CREATE TABLE IF NOT EXISTS request_limits (
  client_key TEXT NOT NULL,
  bucket INTEGER NOT NULL,
  count INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (client_key, bucket)
);
