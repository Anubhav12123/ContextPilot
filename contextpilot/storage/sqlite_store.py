"""SQLite persistence for symbols, conventions, git history, bug patterns,
and architecture entries. ChromaDB stores the embeddings; this stores
everything that benefits from structured queries (lookup by name, filter by
language, order by timestamp).
"""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

from contextpilot.storage.migrations import apply_migrations
from contextpilot.types import (
    ArchitectureEntry,
    BugPattern,
    Convention,
    ConventionCategory,
    GitCommit,
    Symbol,
    SymbolKind,
)


class SQLiteStore:
    def __init__(self, db_path: Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode = WAL")
        apply_migrations(self.conn)

    def close(self) -> None:
        self.conn.close()

    # -- symbols ----------------------------------------------------------

    def upsert_symbols(self, file_path: str, symbols: list[Symbol], chunk_ids: dict[str, str]) -> None:
        self.conn.execute("DELETE FROM symbols WHERE file_path = ?", (file_path,))
        now = time.time()
        rows = [
            (
                s.name,
                s.kind.value,
                s.file_path,
                s.start_line,
                s.end_line,
                s.signature,
                s.docstring,
                s.language,
                s.parent,
                chunk_ids.get(s.name),
                now,
            )
            for s in symbols
        ]
        self.conn.executemany(
            """INSERT INTO symbols
               (name, kind, file_path, start_line, end_line, signature, docstring, language, parent, chunk_id, indexed_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            rows,
        )
        self.conn.commit()

    def delete_symbols_for_file(self, file_path: str) -> None:
        self.conn.execute("DELETE FROM symbols WHERE file_path = ?", (file_path,))
        self.conn.commit()

    def find_symbol(self, name: str) -> list[Symbol]:
        rows = self.conn.execute("SELECT * FROM symbols WHERE name = ?", (name,)).fetchall()
        return [self._row_to_symbol(r) for r in rows]

    def find_symbol_with_chunk_ids(self, name: str) -> list[tuple[Symbol, str | None]]:
        rows = self.conn.execute("SELECT * FROM symbols WHERE name = ?", (name,)).fetchall()
        return [(self._row_to_symbol(r), r["chunk_id"]) for r in rows]

    def symbols_in_file(self, file_path: str) -> list[Symbol]:
        rows = self.conn.execute("SELECT * FROM symbols WHERE file_path = ?", (file_path,)).fetchall()
        return [self._row_to_symbol(r) for r in rows]

    def sample_symbols(self, language: str, limit: int) -> list[Symbol]:
        rows = self.conn.execute(
            "SELECT * FROM symbols WHERE language = ? ORDER BY RANDOM() LIMIT ?", (language, limit)
        ).fetchall()
        return [self._row_to_symbol(r) for r in rows]

    def all_symbols_for_language(self, language: str) -> list[Symbol]:
        rows = self.conn.execute("SELECT * FROM symbols WHERE language = ?", (language,)).fetchall()
        return [self._row_to_symbol(r) for r in rows]

    def distinct_languages(self) -> list[str]:
        return [r[0] for r in self.conn.execute("SELECT DISTINCT language FROM symbols").fetchall()]

    def symbol_count(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM symbols").fetchone()[0]

    @staticmethod
    def _row_to_symbol(row: sqlite3.Row) -> Symbol:
        return Symbol(
            name=row["name"],
            kind=SymbolKind(row["kind"]),
            file_path=row["file_path"],
            start_line=row["start_line"],
            end_line=row["end_line"],
            signature=row["signature"],
            docstring=row["docstring"],
            language=row["language"],
            parent=row["parent"],
        )

    # -- conventions --------------------------------------------------------

    def replace_conventions(self, conventions: list[Convention]) -> None:
        self.conn.execute("DELETE FROM conventions")
        now = time.time()
        rows = [
            (c.category.value, c.language, c.rule, json.dumps(c.examples), c.confidence, c.sample_size, now)
            for c in conventions
        ]
        self.conn.executemany(
            """INSERT INTO conventions (category, language, rule, examples, confidence, sample_size, extracted_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            rows,
        )
        self.conn.commit()

    def get_conventions(self, language: str | None = None, category: str | None = None) -> list[Convention]:
        query = "SELECT * FROM conventions WHERE 1=1"
        params: list = []
        if language:
            query += " AND language = ?"
            params.append(language)
        if category:
            query += " AND category = ?"
            params.append(category)
        rows = self.conn.execute(query, params).fetchall()
        return [
            Convention(
                category=ConventionCategory(r["category"]),
                language=r["language"],
                rule=r["rule"],
                examples=json.loads(r["examples"]),
                confidence=r["confidence"],
                sample_size=r["sample_size"],
            )
            for r in rows
        ]

    def convention_count(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM conventions").fetchone()[0]

    # -- git history --------------------------------------------------------

    def upsert_commit(self, commit: GitCommit) -> None:
        self.conn.execute(
            """INSERT INTO git_commits (hash, message, author, timestamp, summary, files_changed, diff_preview)
               VALUES (?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(hash) DO UPDATE SET summary = excluded.summary""",
            (
                commit.commit_hash,
                commit.message,
                commit.author,
                commit.timestamp,
                commit.summary,
                json.dumps(commit.files_changed),
                commit.diff_preview,
            ),
        )
        self.conn.commit()

    def known_commit_hashes(self) -> set[str]:
        return {r[0] for r in self.conn.execute("SELECT hash FROM git_commits").fetchall()}

    def recent_commits(self, limit: int = 50) -> list[GitCommit]:
        rows = self.conn.execute(
            "SELECT * FROM git_commits ORDER BY timestamp DESC LIMIT ?", (limit,)
        ).fetchall()
        return [self._row_to_commit(r) for r in rows]

    def commits_touching(self, file_path: str, limit: int = 20) -> list[GitCommit]:
        """Matches commits whose `files_changed` JSON contains `file_path` as
        a substring, so both an exact repo-relative path ("src/a/b.py") and
        a bare basename ("b.py") find the right commits.
        """
        rows = self.conn.execute(
            "SELECT * FROM git_commits WHERE files_changed LIKE ? ORDER BY timestamp DESC LIMIT ?",
            (f"%{file_path}%", limit),
        ).fetchall()
        return [self._row_to_commit(r) for r in rows]

    def commit_count(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM git_commits").fetchone()[0]

    @staticmethod
    def _row_to_commit(row: sqlite3.Row) -> GitCommit:
        return GitCommit(
            commit_hash=row["hash"],
            message=row["message"],
            author=row["author"],
            timestamp=row["timestamp"],
            summary=row["summary"],
            files_changed=json.loads(row["files_changed"]),
            diff_preview=row["diff_preview"] or "",
        )

    # -- bug patterns -------------------------------------------------------

    def insert_bug_pattern(self, bug: BugPattern) -> None:
        self.conn.execute(
            """INSERT INTO bug_patterns (pattern, fix, commit_hash, file_path, language, chunk_id)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (bug.pattern, bug.fix, bug.commit_hash, bug.file_path, bug.language, bug.chunk_id),
        )
        self.conn.commit()

    def all_bug_patterns(self) -> list[BugPattern]:
        rows = self.conn.execute("SELECT * FROM bug_patterns").fetchall()
        return [
            BugPattern(
                pattern=r["pattern"],
                fix=r["fix"],
                commit_hash=r["commit_hash"],
                file_path=r["file_path"],
                language=r["language"],
                chunk_id=r["chunk_id"],
            )
            for r in rows
        ]

    def bug_pattern_count(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM bug_patterns").fetchone()[0]

    # -- architecture entries ------------------------------------------------

    def insert_architecture_entry(self, entry: ArchitectureEntry) -> None:
        self.conn.execute(
            """INSERT INTO architecture_entries (file_or_module, source, text, commit_hash, timestamp)
               VALUES (?, ?, ?, ?, ?)""",
            (entry.file_or_module, entry.source, entry.text, entry.commit_hash, entry.timestamp),
        )
        self.conn.commit()

    def architecture_for(self, file_or_module: str) -> list[ArchitectureEntry]:
        rows = self.conn.execute(
            "SELECT * FROM architecture_entries WHERE file_or_module LIKE ? ORDER BY timestamp DESC",
            (f"%{file_or_module}%",),
        ).fetchall()
        return [
            ArchitectureEntry(
                file_or_module=r["file_or_module"],
                source=r["source"],
                text=r["text"],
                commit_hash=r["commit_hash"],
                timestamp=r["timestamp"],
            )
            for r in rows
        ]

    # -- indexed file tracking (for incremental re-index) --------------------

    def get_file_hash(self, file_path: str) -> str | None:
        row = self.conn.execute(
            "SELECT content_hash FROM indexed_files WHERE file_path = ?", (file_path,)
        ).fetchone()
        return row[0] if row else None

    def mark_file_indexed(self, file_path: str, content_hash: str, language: str | None) -> None:
        self.conn.execute(
            """INSERT INTO indexed_files (file_path, content_hash, language, indexed_at)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(file_path) DO UPDATE SET content_hash = excluded.content_hash, indexed_at = excluded.indexed_at""",
            (file_path, content_hash, language, time.time()),
        )
        self.conn.commit()

    def remove_indexed_file(self, file_path: str) -> None:
        self.conn.execute("DELETE FROM indexed_files WHERE file_path = ?", (file_path,))
        self.conn.commit()

    def all_indexed_files(self) -> set[str]:
        return {r[0] for r in self.conn.execute("SELECT file_path FROM indexed_files").fetchall()}

    def file_count(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM indexed_files").fetchone()[0]
