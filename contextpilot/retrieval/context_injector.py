"""Selects and assembles the most relevant context for a task description,
within a token budget — this is what backs the MCP `inject_context` tool
and eliminates the "paste the right files into the prompt" tax.
"""

from __future__ import annotations

from dataclasses import dataclass

from contextpilot.indexing.chunker import trim_to_token_budget
from contextpilot.retrieval.hybrid_retriever import HybridRetriever
from contextpilot.retrieval.reranker import CrossEncoderReranker
from contextpilot.types import SearchResult


@dataclass
class ContextBundle:
    text: str
    sources: list[SearchResult]
    estimated_tokens: int


class ContextInjector:
    def __init__(self, hybrid: HybridRetriever, reranker: CrossEncoderReranker):
        self.hybrid = hybrid
        self.reranker = reranker

    def inject(self, task_description: str, max_tokens: int = 6000, max_candidates: int = 20) -> ContextBundle:
        fused = self.hybrid.search(task_description, fusion_k=max_candidates)
        ranked = self.reranker.rerank(task_description, fused, top_k=max_candidates)

        sections: list[str] = []
        used_sources: list[SearchResult] = []
        budget_remaining = max_tokens
        # Reserve a slice of the budget per candidate so one huge file doesn't
        # crowd out every other relevant chunk.
        per_chunk_budget = max(200, max_tokens // max(1, min(len(ranked), 5)))

        for result in ranked:
            if budget_remaining <= 0:
                break
            content = trim_to_token_budget(result.content, min(per_chunk_budget, budget_remaining))
            header = f"# {result.file_path}:{result.start_line}-{result.end_line}"
            if result.symbol_name:
                header += f" ({result.symbol_name})"
            sections.append(f"{header}\n{content}")
            used_sources.append(result)
            budget_remaining -= len(content) // 4

        text = "\n\n".join(sections)
        return ContextBundle(text=text, sources=used_sources, estimated_tokens=len(text) // 4)
