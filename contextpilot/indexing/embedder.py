"""Embedding generation with three interchangeable backends and a shared
content-hash cache in front of all of them, so re-indexing unchanged code
never re-embeds it.

- "local"  — sentence-transformers, runs on-device, no network after the
             first model download, no API key. Default.
- "ollama" — nomic-embed-text via a local Ollama daemon. Matches the
             blueprint's original design; opt-in because it requires Ollama
             to be installed and running separately.
- "openai" — text-embedding-3-small. Opt-in, requires OPENAI_API_KEY, is the
             only backend that leaves the machine.
"""

from __future__ import annotations

import sqlite3
from abc import ABC, abstractmethod

import numpy as np

from contextpilot.config import Settings
from contextpilot.exceptions import EmbeddingError
from contextpilot.storage.cache import EmbeddingCache


class EmbeddingBackend(ABC):
    name: str
    dimension: int

    @abstractmethod
    def embed(self, texts: list[str]) -> list[np.ndarray]: ...

    def embed_one(self, text: str) -> np.ndarray:
        return self.embed([text])[0]


class LocalEmbeddingBackend(EmbeddingBackend):
    """sentence-transformers running fully on-device."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as e:
            raise EmbeddingError("local", "sentence-transformers is not installed") from e
        self.name = f"local:{model_name}"
        self._model = SentenceTransformer(model_name)
        get_dim = getattr(self._model, "get_embedding_dimension", None) or self._model.get_sentence_embedding_dimension
        self.dimension = get_dim()

    def embed(self, texts: list[str]) -> list[np.ndarray]:
        if not texts:
            return []
        vectors = self._model.encode(texts, convert_to_numpy=True, show_progress_bar=False)
        return [np.asarray(v, dtype=np.float32) for v in vectors]


class OllamaEmbeddingBackend(EmbeddingBackend):
    """Local embeddings via a running Ollama daemon (nomic-embed-text)."""

    def __init__(self, host: str = "http://localhost:11434", model: str = "nomic-embed-text"):
        try:
            import ollama
        except ImportError as e:
            raise EmbeddingError("ollama", "the `ollama` python package is not installed") from e
        self.name = f"ollama:{model}"
        self._client = ollama.Client(host=host)
        self._model = model
        try:
            probe = self._client.embed(model=self._model, input="dimension probe")
            self.dimension = len(probe["embeddings"][0])
        except Exception as e:
            raise EmbeddingError(
                "ollama", f"could not reach Ollama at {host} (is `ollama serve` running and is "
                f"`{model}` pulled?): {e}"
            ) from e

    def embed(self, texts: list[str]) -> list[np.ndarray]:
        if not texts:
            return []
        try:
            response = self._client.embed(model=self._model, input=texts)
        except Exception as e:
            raise EmbeddingError("ollama", str(e)) from e
        return [np.asarray(v, dtype=np.float32) for v in response["embeddings"]]


class OpenAIEmbeddingBackend(EmbeddingBackend):
    def __init__(self, api_key: str, model: str = "text-embedding-3-small"):
        try:
            from openai import OpenAI
        except ImportError as e:
            raise EmbeddingError("openai", "the `openai` python package is not installed") from e
        self.name = f"openai:{model}"
        self._client = OpenAI(api_key=api_key)
        self._model = model
        self.dimension = 1536 if model == "text-embedding-3-small" else 3072

    def embed(self, texts: list[str]) -> list[np.ndarray]:
        if not texts:
            return []
        try:
            response = self._client.embeddings.create(model=self._model, input=texts)
        except Exception as e:
            raise EmbeddingError("openai", str(e)) from e
        return [np.asarray(item.embedding, dtype=np.float32) for item in response.data]


def build_backend(settings: Settings) -> EmbeddingBackend:
    backend = settings.embedding_backend
    if backend == "local":
        return LocalEmbeddingBackend(settings.local_embedding_model)
    if backend == "ollama":
        return OllamaEmbeddingBackend(settings.ollama_host, settings.ollama_model)
    if backend == "openai":
        if not settings.openai_api_key:
            raise EmbeddingError("openai", "OPENAI_API_KEY is not set")
        return OpenAIEmbeddingBackend(settings.openai_api_key, settings.openai_embedding_model)
    raise EmbeddingError(backend, "unknown embedding backend (expected local, ollama, or openai)")


class CachedEmbedder:
    """Wraps an `EmbeddingBackend` with the content-hash cache, so callers
    never have to think about caching themselves.
    """

    def __init__(self, backend: EmbeddingBackend, cache_conn: sqlite3.Connection):
        self.backend = backend
        self.cache = EmbeddingCache(cache_conn)

    def embed_chunks(self, texts: list[str]) -> tuple[list[np.ndarray], int, int]:
        """Returns (embeddings in input order, cache_hits, cache_misses)."""
        hits, miss_indices = self.cache.get_many(texts, self.backend.name)
        if miss_indices:
            miss_texts = [texts[i] for i in miss_indices]
            fresh = self.backend.embed(miss_texts)
            self.cache.put_many(miss_texts, self.backend.name, fresh)
            for idx, emb in zip(miss_indices, fresh, strict=True):
                hits[idx] = emb
        return [hits[i] for i in range(len(texts))], len(texts) - len(miss_indices), len(miss_indices)
