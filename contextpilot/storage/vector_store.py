"""ChromaDB wrapper for the code-chunk vector index.

We always supply our own embeddings (from `indexing/embedder.py`), so the
collection is created with `embedding_function=None` — this guarantees
ContextPilot never silently downloads or invokes Chroma's default embedding
model, keeping the "fully local, one embedding path" guarantee honest.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import chromadb
import numpy as np

from contextpilot.types import CodeChunk, SearchResult

COLLECTION_NAME = "code_chunks"


class VectorStore:
    def __init__(self, persist_dir: Path):
        persist_dir.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(persist_dir))
        self.collection = self.client.get_or_create_collection(
            name=COLLECTION_NAME, embedding_function=None, metadata={"hnsw:space": "cosine"}
        )

    def upsert_chunks(self, chunks: list[CodeChunk], embeddings: list[np.ndarray]) -> None:
        if not chunks:
            return
        self.collection.upsert(
            ids=[c.chunk_id for c in chunks],
            embeddings=[np.asarray(e, dtype=np.float32).tolist() for e in embeddings],
            documents=[c.content for c in chunks],
            metadatas=[
                {
                    "file_path": c.file_path,
                    "language": c.language,
                    "start_line": c.start_line,
                    "end_line": c.end_line,
                    "symbol_name": c.symbol_name or "",
                    "symbol_kind": c.symbol_kind.value if c.symbol_kind else "",
                    "content_hash": c.content_hash,
                }
                for c in chunks
            ],
        )

    def delete_for_file(self, file_path: str) -> None:
        self.collection.delete(where={"file_path": file_path})

    def query(
        self, query_embedding: np.ndarray, k: int = 50, where: dict[str, Any] | None = None
    ) -> list[SearchResult]:
        if self.collection.count() == 0:
            return []
        n_results = min(k, self.collection.count())
        result = self.collection.query(
            query_embeddings=[np.asarray(query_embedding, dtype=np.float32).tolist()],
            n_results=n_results,
            where=where,
        )
        return self._to_search_results(result)

    def get_by_id(self, chunk_id: str) -> SearchResult | None:
        result = self.collection.get(ids=[chunk_id], include=["documents", "metadatas"])
        if not result["ids"]:
            return None
        meta = result["metadatas"][0]
        return SearchResult(
            chunk_id=chunk_id,
            file_path=meta["file_path"],
            content=result["documents"][0],
            start_line=meta["start_line"],
            end_line=meta["end_line"],
            language=meta["language"],
            score=1.0,
            retriever="direct",
            symbol_name=meta.get("symbol_name") or None,
            metadata=meta,
        )

    def get_all_documents(self) -> list[SearchResult]:
        """Used by BM25, which needs the full raw-text corpus (not a vector search)."""
        if self.collection.count() == 0:
            return []
        result = self.collection.get(include=["documents", "metadatas"])
        out = []
        for cid, doc, meta in zip(result["ids"], result["documents"], result["metadatas"], strict=True):
            out.append(
                SearchResult(
                    chunk_id=cid,
                    file_path=meta["file_path"],
                    content=doc,
                    start_line=meta["start_line"],
                    end_line=meta["end_line"],
                    language=meta["language"],
                    score=0.0,
                    retriever="corpus",
                    symbol_name=meta.get("symbol_name") or None,
                    metadata=meta,
                )
            )
        return out

    def count(self) -> int:
        return self.collection.count()

    @staticmethod
    def _to_search_results(result: dict) -> list[SearchResult]:
        out = []
        ids = result["ids"][0]
        docs = result["documents"][0]
        metas = result["metadatas"][0]
        distances = result["distances"][0]
        for cid, doc, meta, dist in zip(ids, docs, metas, distances, strict=True):
            similarity = 1.0 - dist  # cosine space: distance = 1 - cosine_similarity
            out.append(
                SearchResult(
                    chunk_id=cid,
                    file_path=meta["file_path"],
                    content=doc,
                    start_line=meta["start_line"],
                    end_line=meta["end_line"],
                    language=meta["language"],
                    score=similarity,
                    retriever="dense",
                    symbol_name=meta.get("symbol_name") or None,
                    metadata=meta,
                )
            )
        return out
