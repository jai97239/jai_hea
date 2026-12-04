ALTER TABLE self_development_state ADD COLUMN run_date TEXT;
ALTER TABLE self_development_state ADD COLUMN cycles_today INTEGER NOT NULL DEFAULT 0;
ALTER TABLE self_development_state ADD COLUMN last_topic TEXT;
ALTER TABLE self_development_state ADD COLUMN total_cycles INTEGER NOT NULL DEFAULT 0;
