"""Specialized retriever for "has this bug happened before?" queries.
Embeds the (small) set of extracted bug patterns and the incoming
error message / code snippet with the same embedder used for indexing, so
this reuses the content-hash cache instead of needing a separate index.
"""

from __future__ import annotations

import numpy as np

from contextpilot.indexing.embedder import CachedEmbedder
from contextpilot.storage.sqlite_store import SQLiteStore
from contextpilot.types import BugPattern


def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    denom = (np.linalg.norm(a) * np.linalg.norm(b)) or 1e-9
    return float(np.dot(a, b) / denom)


class BugRetriever:
    def __init__(self, store: SQLiteStore, embedder: CachedEmbedder):
        self.store = store
        self.embedder = embedder

    def retrieve(self, error_message: str | None, code_snippet: str | None, k: int = 5) -> list[tuple[BugPattern, float]]:
        query_text = error_message or code_snippet or ""
        if not query_text.strip():
            return []
        bugs = self.store.all_bug_patterns()
        if not bugs:
            return []

        texts = [f"{b.pattern}\n{b.fix}" for b in bugs]
        embeddings, _, _ = self.embedder.embed_chunks(texts)
        query_embedding = self.embedder.backend.embed_one(query_text)

        scored = [(bug, _cosine(query_embedding, emb)) for bug, emb in zip(bugs, embeddings, strict=True)]
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:k]
