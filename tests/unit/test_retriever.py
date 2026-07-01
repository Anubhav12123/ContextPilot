from __future__ import annotations

from contextpilot.retrieval.bm25_retriever import tokenize
from contextpilot.retrieval.hybrid_retriever import reciprocal_rank_fusion
from contextpilot.types import SearchResult


def _result(chunk_id: str, score: float = 0.0) -> SearchResult:
    return SearchResult(
        chunk_id=chunk_id,
        file_path=f"{chunk_id}.py",
        content=f"content for {chunk_id}",
        start_line=1,
        end_line=2,
        language="python",
        score=score,
        retriever="test",
    )


def test_tokenize_splits_snake_case_and_camel_case():
    tokens = tokenize("process_webhook_payload")
    assert "process_webhook_payload" in tokens
    assert "process" in tokens
    assert "webhook" in tokens
    assert "payload" in tokens

    camel_tokens = tokenize("processWebhookPayload")
    assert "process" in camel_tokens
    assert "webhook" in camel_tokens
    assert "payload" in camel_tokens


def test_reciprocal_rank_fusion_rewards_agreement():
    # "a" is ranked #1 in both lists -> should win the fused ranking even
    # though "b" is ranked #1 in only one list.
    dense = [_result("a"), _result("b"), _result("c")]
    sparse = [_result("a"), _result("d"), _result("b")]

    fused = reciprocal_rank_fusion([dense, sparse])
    fused_ids = [r.chunk_id for r in fused]

    assert fused_ids[0] == "a"
    assert set(fused_ids) == {"a", "b", "c", "d"}
    assert all(r.retriever == "fused" for r in fused)
    # scores must be monotonically non-increasing
    scores = [r.score for r in fused]
    assert scores == sorted(scores, reverse=True)


def test_reciprocal_rank_fusion_handles_empty_lists():
    assert reciprocal_rank_fusion([[], []]) == []
    only_dense = reciprocal_rank_fusion([[_result("a")], []])
    assert [r.chunk_id for r in only_dense] == ["a"]
