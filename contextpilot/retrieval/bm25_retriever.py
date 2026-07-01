"""BM25 sparse retrieval over the raw chunk text. Complements dense
retrieval by nailing exact symbol/keyword matches — e.g. searching for
`process_webhook_payload` should find that function immediately even if its
embedding isn't the closest by cosine similarity.
"""

from __future__ import annotations

import re
import time

from rank_bm25 import BM25Okapi

from contextpilot.storage.vector_store import VectorStore
from contextpilot.types import SearchResult

_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|[0-9]+")


def tokenize(text: str) -> list[str]:
    """Splits on word boundaries and also breaks `snake_case` /
    `camelCase` identifiers into sub-tokens, so a query for "webhook" finds
    `process_webhook_payload`.
    """
    tokens: list[str] = []
    # Extract raw identifiers before lowercasing — camelCase splitting needs
    # the original casing to find the word boundaries.
    for raw in _TOKEN_RE.findall(text):
        tokens.append(raw.lower())
        parts = re.split(r"_+", raw)
        if len(parts) > 1:
            tokens.extend(p.lower() for p in parts if p)
        camel_parts = re.findall(r"[A-Za-z0-9]+", re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", raw))
        if len(camel_parts) > 1:
            tokens.extend(p.lower() for p in camel_parts)
    return tokens


class BM25Retriever:
    """Rebuilds its index lazily whenever the underlying corpus size
    changes — cheap enough for the local, single-repo indexes ContextPilot
    targets, and avoids ever serving results from a stale BM25 index.
    """

    def __init__(self, vector_store: VectorStore, refresh_interval_seconds: float = 5.0):
        self.vector_store = vector_store
        self._refresh_interval = refresh_interval_seconds
        self._bm25: BM25Okapi | None = None
        self._corpus: list[SearchResult] = []
        self._last_built = 0.0
        self._last_count = -1

    def _maybe_rebuild(self) -> None:
        now = time.time()
        current_count = self.vector_store.count()
        if self._bm25 is not None and current_count == self._last_count and now - self._last_built < self._refresh_interval:
            return
        if self._bm25 is not None and current_count == self._last_count:
            self._last_built = now
            return
        self._corpus = self.vector_store.get_all_documents()
        tokenized = [tokenize(r.content) for r in self._corpus]
        self._bm25 = BM25Okapi(tokenized) if tokenized else None
        self._last_count = current_count
        self._last_built = now

    def search(self, query: str, k: int = 50) -> list[SearchResult]:
        self._maybe_rebuild()
        if self._bm25 is None or not self._corpus:
            return []
        scores = self._bm25.get_scores(tokenize(query))
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:k]
        results = []
        for idx in ranked:
            if scores[idx] <= 0:
                continue
            base = self._corpus[idx]
            results.append(base.model_copy(update={"score": float(scores[idx]), "retriever": "bm25"}))
        return results
