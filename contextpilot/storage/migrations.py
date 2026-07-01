"""SQLite schema migrations. Each migration is a plain SQL script keyed by
an integer version; `apply_migrations` runs whichever scripts are newer than
the DB's current `user_version` pragma, in order. This lets an index built by
an older ContextPilot version upgrade in place instead of requiring a full
re-index.
"""

from __future__ import annotations

import sqlite3

MIGRATIONS: list[str] = [
    # v1 — initial schema
    """
    CREATE TABLE IF NOT EXISTS symbols (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        name        TEXT NOT NULL,
        kind        TEXT NOT NULL,
        file_path   TEXT NOT NULL,
        start_line  INTEGER,
        end_line    INTEGER,
        signature   TEXT,
        docstring   TEXT,
        language    TEXT NOT NULL,
        parent      TEXT,
        chunk_id    TEXT,
        indexed_at  REAL NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_symbol_name ON symbols(name);
    CREATE INDEX IF NOT EXISTS idx_symbol_file ON symbols(file_path);

    CREATE TABLE IF NOT EXISTS conventions (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        category    TEXT NOT NULL,
        language    TEXT NOT NULL,
        rule        TEXT NOT NULL,
        examples    TEXT NOT NULL,
        confidence  REAL NOT NULL,
        sample_size INTEGER NOT NULL DEFAULT 0,
        extracted_at REAL NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_convention_lang ON conventions(language, category);

    CREATE TABLE IF NOT EXISTS git_commits (
        hash          TEXT PRIMARY KEY,
        message       TEXT NOT NULL,
        author        TEXT NOT NULL,
        timestamp     REAL NOT NULL,
        summary       TEXT,
        files_changed TEXT NOT NULL,
        diff_preview  TEXT
    );
    CREATE INDEX IF NOT EXISTS idx_commit_timestamp ON git_commits(timestamp);

    CREATE TABLE IF NOT EXISTS bug_patterns (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        pattern     TEXT NOT NULL,
        fix         TEXT NOT NULL,
        commit_hash TEXT,
        file_path   TEXT,
        language    TEXT,
        chunk_id    TEXT
    );

    CREATE TABLE IF NOT EXISTS architecture_entries (
        id             INTEGER PRIMARY KEY AUTOINCREMENT,
        file_or_module TEXT NOT NULL,
        source         TEXT NOT NULL,
        text           TEXT NOT NULL,
        commit_hash    TEXT,
        timestamp      REAL
    );
    CREATE INDEX IF NOT EXISTS idx_arch_module ON architecture_entries(file_or_module);

    CREATE TABLE IF NOT EXISTS embedding_cache (
        content_hash TEXT PRIMARY KEY,
        model        TEXT NOT NULL,
        embedding    BLOB NOT NULL,
        created_at   REAL NOT NULL
    );

    CREATE TABLE IF NOT EXISTS indexed_files (
        file_path    TEXT PRIMARY KEY,
        content_hash TEXT NOT NULL,
        language     TEXT,
        indexed_at   REAL NOT NULL
    );
    """,
]


def apply_migrations(conn: sqlite3.Connection) -> None:
    current = conn.execute("PRAGMA user_version").fetchone()[0]
    for version in range(current, len(MIGRATIONS)):
        conn.executescript(MIGRATIONS[version])
        conn.execute(f"PRAGMA user_version = {version + 1}")
    conn.commit()
