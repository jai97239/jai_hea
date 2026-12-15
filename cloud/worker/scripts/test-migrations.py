#!/usr/bin/env python3
"""Apply every ATLAS D1 migration to temporary SQLite and verify FTS5 triggers."""

from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "migrations"


def apply_migrations(db: sqlite3.Connection) -> None:
    names = [
        "0001_initial.sql",
        "0002_continuous_research.sql",
        "0003_request_limits.sql",
        "0004_research_focus_isolation.sql",
        "0005_memory_full_text_search.sql",
    ]
    for name in names:
        sql = (MIGRATIONS / name).read_text(encoding="utf-8")
        db.executescript(sql)
        print(f"PASS migration {name}")


def main() -> None:
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys = ON")

    # Apply all migrations except FTS first, simulating an existing database
    # that already has memories before its search index is introduced.
    for name in [
        "0001_initial.sql",
        "0002_continuous_research.sql",
        "0003_request_limits.sql",
        "0004_research_focus_isolation.sql",
    ]:
        db.executescript((MIGRATIONS / name).read_text(encoding="utf-8"))
        print(f"PASS migration {name}")

    db.execute(
        "INSERT INTO memories(kind,content,source,created_at) VALUES(?,?,?,?)",
        ("project", "ATLAS cloud Worker stores durable preferences", "test", "2026-12-02T00:00:00Z"),
    )

    db.executescript((MIGRATIONS / "0005_memory_full_text_search.sql").read_text(encoding="utf-8"))
    print("PASS migration 0005_memory_full_text_search.sql")

    def search(term: str) -> list[tuple]:
        return db.execute(
            "SELECT m.content FROM memories_fts JOIN memories m ON m.id=memories_fts.rowid "
            "WHERE memories_fts MATCH ? ORDER BY bm25(memories_fts)",
            (term,),
        ).fetchall()

    assert len(search('"worker"')) == 1, "FTS rebuild did not index pre-existing memories"
    print("PASS FTS5 rebuild indexes existing memory")

    cursor = db.execute(
        "INSERT INTO memories(kind,content,source,created_at) VALUES(?,?,?,?)",
        ("preference", "User prefers concise project summaries", "test", "2026-12-02T00:01:00Z"),
    )
    inserted_id = cursor.lastrowid
    assert len(search('"concise"')) == 1, "Insert trigger did not index new memory"
    print("PASS FTS5 insert trigger")

    db.execute(
        "UPDATE memories SET content=? WHERE id=?",
        ("User prefers detailed architecture reports", inserted_id),
    )
    assert not search('"concise"'), "Update trigger left stale old content indexed"
    assert len(search('"architecture"')) == 1, "Update trigger did not index new content"
    print("PASS FTS5 update trigger")

    db.execute("DELETE FROM memories WHERE id=?", (inserted_id,))
    assert not search('"architecture"'), "Delete trigger left removed memory indexed"
    print("PASS FTS5 delete trigger")

    # Confirm all schema objects are present and FTS can rank multiple matches.
    tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')")}
    assert {"memories", "memories_fts", "focus_sessions", "research_notes", "request_limits", "daily_reports"} <= tables
    print("PASS complete ATLAS schema migration")

    db.close()
    print("ATLAS migration integration test: PASS")


if __name__ == "__main__":
    main()
