"""Cross-encoder reranking. The bi-encoder (embedding cosine similarity)
used in Stage 1 is fast but approximate — it scores query and chunk
independently. A cross-encoder reads (query, chunk) together and is
significantly more accurate, at a cost that's only affordable on the
already-narrowed top-20 candidates, not the full index.
"""

from __future__ import annotations

from functools import lru_cache

from contextpilot.types import SearchResult

DEFAULT_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"


@lru_cache(maxsize=2)
def _load_cross_encoder(model_name: str):
    from sentence_transformers import CrossEncoder

    return CrossEncoder(model_name)


class CrossEncoderReranker:
    def __init__(self, model_name: str = DEFAULT_MODEL):
        self.model_name = model_name
        self._model = _load_cross_encoder(model_name)

    def rerank(self, query: str, candidates: list[SearchResult], top_k: int = 5) -> list[SearchResult]:
        if not candidates:
            return []
        pairs = [(query, c.content) for c in candidates]
        scores = self._model.predict(pairs)
        scored = list(zip(candidates, scores, strict=True))
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return [
            c.model_copy(update={"score": float(score), "retriever": "reranked"})
            for c, score in scored[:top_k]
        ]
