"""Content-hash-keyed embedding cache. Re-indexing an unchanged function
should never call the embedding model again — this is what makes incremental
re-indexing on file save fast instead of re-embedding the whole repo.
"""

from __future__ import annotations

import hashlib
import sqlite3
import time

import numpy as np


def content_hash(text: str, model: str) -> str:
    return hashlib.sha256(f"{model}:{text}".encode()).hexdigest()


class EmbeddingCache:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def get(self, text: str, model: str) -> np.ndarray | None:
        h = content_hash(text, model)
        row = self.conn.execute(
            "SELECT embedding FROM embedding_cache WHERE content_hash = ? AND model = ?", (h, model)
        ).fetchone()
        if row is None:
            return None
        return np.frombuffer(row[0], dtype=np.float32)

    def put(self, text: str, model: str, embedding: np.ndarray) -> None:
        h = content_hash(text, model)
        self.conn.execute(
            """INSERT INTO embedding_cache (content_hash, model, embedding, created_at)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(content_hash) DO UPDATE SET embedding = excluded.embedding""",
            (h, model, np.asarray(embedding, dtype=np.float32).tobytes(), time.time()),
        )
        self.conn.commit()

    def get_many(self, texts: list[str], model: str) -> tuple[dict[int, np.ndarray], list[int]]:
        """Returns (index -> cached embedding, list of indices still needing embedding)."""
        hits: dict[int, np.ndarray] = {}
        misses: list[int] = []
        for i, text in enumerate(texts):
            cached = self.get(text, model)
            if cached is not None:
                hits[i] = cached
            else:
                misses.append(i)
        return hits, misses

    def put_many(self, texts: list[str], model: str, embeddings: list[np.ndarray]) -> None:
        now = time.time()
        rows = [
            (content_hash(t, model), model, np.asarray(e, dtype=np.float32).tobytes(), now)
            for t, e in zip(texts, embeddings, strict=True)
        ]
        self.conn.executemany(
            """INSERT INTO embedding_cache (content_hash, model, embedding, created_at)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(content_hash) DO UPDATE SET embedding = excluded.embedding""",
            rows,
        )
        self.conn.commit()

    def size(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM embedding_cache").fetchone()[0]
