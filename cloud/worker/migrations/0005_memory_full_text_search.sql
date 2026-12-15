CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(
  content,
  kind,
  source,
  content='memories',
  content_rowid='id'
);

INSERT INTO memories_fts(memories_fts) VALUES('rebuild');

CREATE TRIGGER IF NOT EXISTS memories_fts_insert AFTER INSERT ON memories BEGIN
  INSERT INTO memories_fts(rowid,content,kind,source)
  VALUES(new.id,new.content,new.kind,new.source);
END;

CREATE TRIGGER IF NOT EXISTS memories_fts_delete AFTER DELETE ON memories BEGIN
  INSERT INTO memories_fts(memories_fts,rowid,content,kind,source)
  VALUES('delete',old.id,old.content,old.kind,old.source);
END;

CREATE TRIGGER IF NOT EXISTS memories_fts_update AFTER UPDATE ON memories BEGIN
  INSERT INTO memories_fts(memories_fts,rowid,content,kind,source)
  VALUES('delete',old.id,old.content,old.kind,old.source);
  INSERT INTO memories_fts(rowid,content,kind,source)
  VALUES(new.id,new.content,new.kind,new.source);
END;
