"""Hybrid retrieval: dense (embedding cosine similarity) + sparse (BM25),
combined with Reciprocal Rank Fusion. Dense retrieval is strong at semantic
similarity ("how does authentication work"); BM25 is strong at exact
identifier matches. RRF combines both without needing to calibrate scores
that live on different scales.
"""

from __future__ import annotations

from contextpilot.indexing.embedder import CachedEmbedder
from contextpilot.retrieval.bm25_retriever import BM25Retriever
from contextpilot.storage.vector_store import VectorStore
from contextpilot.types import SearchResult

RRF_K = 60  # standard smoothing constant from the RRF paper


def reciprocal_rank_fusion(
    ranked_lists: list[list[SearchResult]], k: int = RRF_K
) -> list[SearchResult]:
    scores: dict[str, float] = {}
    best_result: dict[str, SearchResult] = {}
    for ranked in ranked_lists:
        for rank, result in enumerate(ranked):
            scores[result.chunk_id] = scores.get(result.chunk_id, 0.0) + 1.0 / (k + rank + 1)
            if result.chunk_id not in best_result:
                best_result[result.chunk_id] = result

    fused = []
    for chunk_id, score in sorted(scores.items(), key=lambda item: item[1], reverse=True):
        base = best_result[chunk_id]
        fused.append(base.model_copy(update={"score": score, "retriever": "fused"}))
    return fused


class HybridRetriever:
    def __init__(self, vector_store: VectorStore, embedder: CachedEmbedder, bm25: BM25Retriever | None = None):
        self.vector_store = vector_store
        self.embedder = embedder
        self.bm25 = bm25 or BM25Retriever(vector_store)

    def search(
        self, query: str, dense_k: int = 50, sparse_k: int = 50, fusion_k: int = 20
    ) -> list[SearchResult]:
        query_embedding = self.embedder.backend.embed_one(query)
        dense_results = self.vector_store.query(query_embedding, k=dense_k)
        sparse_results = self.bm25.search(query, k=sparse_k)
        fused = reciprocal_rank_fusion([dense_results, sparse_results])
        return fused[:fusion_k]
