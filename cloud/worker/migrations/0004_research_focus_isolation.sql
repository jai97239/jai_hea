ALTER TABLE research_notes ADD COLUMN focus_goal TEXT NOT NULL DEFAULT '';
CREATE INDEX IF NOT EXISTS idx_research_notes_focus ON research_notes(focus_goal, id);
