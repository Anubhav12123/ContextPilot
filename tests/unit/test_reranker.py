from __future__ import annotations

import pytest

from contextpilot.retrieval.reranker import CrossEncoderReranker
from contextpilot.types import SearchResult


def _result(chunk_id: str, content: str) -> SearchResult:
    return SearchResult(
        chunk_id=chunk_id,
        file_path=f"{chunk_id}.py",
        content=content,
        start_line=1,
        end_line=2,
        language="python",
        score=0.0,
        retriever="fused",
    )


@pytest.mark.slow
def test_reranker_promotes_the_more_relevant_chunk():
    reranker = CrossEncoderReranker()
    query = "how do I open a file for reading in python"
    candidates = [
        _result("irrelevant", "def add(a, b):\n    return a + b"),
        _result("relevant", "def open_file(path):\n    return open(path, 'r').read()"),
    ]

    # Feed them in the "wrong" order on purpose — the reranker should fix it.
    reranked = reranker.rerank(query, candidates, top_k=2)

    assert reranked[0].chunk_id == "relevant"
    assert reranked[0].score > reranked[1].score
    assert all(r.retriever == "reranked" for r in reranked)


def test_reranker_handles_empty_candidates():
    reranker = CrossEncoderReranker()
    assert reranker.rerank("anything", [], top_k=5) == []
