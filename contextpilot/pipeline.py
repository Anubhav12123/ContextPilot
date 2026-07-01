"""Wires the indexing engine, storage, and retrieval layers into one object
that the MCP server, FastAPI backend, and CLI all share — so each surface
doesn't reinvent its own construction of the retrieval stack.
"""

from __future__ import annotations

from pathlib import Path

from contextpilot.config import Settings, get_settings
from contextpilot.exceptions import IndexNotFoundError
from contextpilot.indexing.ast_parser import parse_source
from contextpilot.indexing.convention_extractor import (
    extract_error_pattern_label,
    extract_naming_style_label,
    naming_style_of,
)
from contextpilot.indexing.engine import IndexingEngine
from contextpilot.llm import get_llm_client
from contextpilot.retrieval.architecture_retriever import ArchitectureRetriever
from contextpilot.retrieval.bm25_retriever import BM25Retriever
from contextpilot.retrieval.bug_retriever import BugRetriever
from contextpilot.retrieval.context_injector import ContextBundle, ContextInjector
from contextpilot.retrieval.convention_retriever import ConventionRetriever
from contextpilot.retrieval.hybrid_retriever import HybridRetriever
from contextpilot.retrieval.query_router import QueryRouter
from contextpilot.retrieval.reranker import CrossEncoderReranker
from contextpilot.retrieval.symbol_retriever import SymbolRetriever
from contextpilot.types import (
    AskAnswer,
    ConventionCategory,
    ConventionViolation,
    IndexStats,
    SymbolKind,
)

_ANSWER_PROMPT = """You are answering a question about a specific codebase using only the \
context below. Cite file paths when relevant. If the context doesn't contain the answer, say so \
plainly instead of guessing.

Question: {question}

Context:
{context}
"""


class ContextPilotPipeline:
    def __init__(self, repo_root: Path, settings: Settings | None = None):
        self.repo_root = repo_root.resolve()
        self.settings = settings or get_settings()
        self.engine = IndexingEngine(self.repo_root, self.settings)
        self.store = self.engine.store
        self.vector_store = self.engine.vector_store

        self._bm25 = BM25Retriever(self.vector_store)
        self._hybrid: HybridRetriever | None = None
        self._reranker: CrossEncoderReranker | None = None
        self._router: QueryRouter | None = None
        self._injector: ContextInjector | None = None
        self._llm = get_llm_client()

    # Lazily build the heavier retrieval components (embedding model,
    # cross-encoder) only when a query actually needs them.
    @property
    def hybrid(self) -> HybridRetriever:
        if self._hybrid is None:
            self._hybrid = HybridRetriever(self.vector_store, self.engine.embedder, self._bm25)
        return self._hybrid

    @property
    def reranker(self) -> CrossEncoderReranker:
        if self._reranker is None:
            self._reranker = CrossEncoderReranker(self.settings.reranker_model)
        return self._reranker

    @property
    def router(self) -> QueryRouter:
        if self._router is None:
            self._router = QueryRouter(
                store=self.store,
                hybrid=self.hybrid,
                reranker=self.reranker,
                symbol_retriever=SymbolRetriever(self.store, self.vector_store),
                bug_retriever=BugRetriever(self.store, self.engine.embedder),
                architecture_retriever=ArchitectureRetriever(self.store),
                convention_retriever=ConventionRetriever(self.store),
            )
        return self._router

    @property
    def injector(self) -> ContextInjector:
        if self._injector is None:
            self._injector = ContextInjector(self.hybrid, self.reranker)
        return self._injector

    def require_index(self) -> None:
        if self.store.file_count() == 0:
            raise IndexNotFoundError(str(self.repo_root))

    # -- high-level operations ------------------------------------------------

    def search(self, query: str, k: int = 5) -> list:
        self.require_index()
        fused = self.hybrid.search(query, fusion_k=max(k, self.settings.fusion_top_k))
        return self.reranker.rerank(query, fused, top_k=k)

    def ask(self, question: str, k: int | None = None) -> AskAnswer:
        self.require_index()
        k = k or self.settings.qa_result_k
        routed = self.router.route(question, top_k=k)
        sources = routed.general

        context_parts = [f"[{s.file_path}:{s.start_line}-{s.end_line}]\n{s.content}" for s in sources]
        if routed.conventions:
            context_parts.append(
                "Conventions:\n" + "\n".join(f"- {c.rule} (confidence {c.confidence:.0%})" for c in routed.conventions)
            )
        if routed.architecture_docs:
            context_parts.append(
                "Architecture notes:\n" + "\n".join(f"- {d.text[:300]}" for d in routed.architecture_docs[:5])
            )
        if routed.architecture_commits:
            commit_lines = "\n".join(f"- {c.summary or c.message.splitlines()[0]}" for c in routed.architecture_commits[:5])
            context_parts.append(f"Related commits:\n{commit_lines}")
        if routed.bugs:
            context_parts.append(
                "Similar past bugs:\n" + "\n".join(f"- {b.pattern} -> {b.fix}" for b, _score in routed.bugs[:5])
            )

        context = "\n\n".join(context_parts) if context_parts else "(no relevant context found)"

        if self._llm is not None and context_parts:
            try:
                answer = self._llm.complete(_ANSWER_PROMPT.format(question=question, context=context[:8000]), max_tokens=600)
            except Exception:
                answer = self._extractive_answer(sources)
        else:
            answer = self._extractive_answer(sources)

        return AskAnswer(answer=answer, sources=sources, query=question)

    @staticmethod
    def _extractive_answer(sources: list) -> str:
        if not sources:
            return "No relevant code found for this query. Try indexing the repo first with `contextpilot index .`"
        top = sources[0]
        return (
            f"(No ANTHROPIC_API_KEY configured — showing the top matching chunk instead of a "
            f"generated answer.)\n\nMost relevant match: {top.file_path}:{top.start_line}-{top.end_line}"
            + (f" ({top.symbol_name})" if top.symbol_name else "")
            + f"\n\n{top.content[:1000]}"
        )

    def find_similar(self, code_snippet: str, k: int = 5) -> list:
        """Dense-only search: given a code snippet, find the most similar
        patterns already in the codebase by embedding similarity — no BM25
        keyword matching, since a code-to-code query has no keywords to
        anchor on.
        """
        self.require_index()
        query_embedding = self.engine.embedder.backend.embed_one(code_snippet)
        return self.vector_store.query(query_embedding, k=k)

    def inject_context(self, task_description: str, max_tokens: int = 6000) -> ContextBundle:
        self.require_index()
        return self.injector.inject(task_description, max_tokens=max_tokens)

    def check_conventions(self, code: str, language: str) -> list[ConventionViolation]:
        conventions = self.store.get_conventions(language=language)
        if not conventions:
            return []
        try:
            parsed = parse_source(code, language)
        except Exception:
            return []
        symbols = parsed.symbols()

        violations: list[ConventionViolation] = []
        for conv in conventions:
            if conv.category == ConventionCategory.NAMING:
                expected = extract_naming_style_label(conv.rule)
                if not expected:
                    continue
                is_type_rule = "class" in conv.rule.lower() or "interface" in conv.rule.lower()
                kinds = {SymbolKind.CLASS, SymbolKind.INTERFACE} if is_type_rule else {SymbolKind.FUNCTION, SymbolKind.METHOD}
                for s in symbols:
                    if s.kind not in kinds or s.name.startswith("<"):
                        continue
                    actual = naming_style_of(s.name)
                    if actual != expected:
                        example = conv.examples[0] if conv.examples else f"my_{expected.split('_')[0]}"
                        suggestion = f"'{s.name}' doesn't follow {expected} used elsewhere in this codebase (e.g. `{example}`)."
                        violations.append(
                            ConventionViolation(
                                convention=conv,
                                line=s.start_line,
                                excerpt=s.signature or s.name,
                                suggestion=suggestion,
                            )
                        )
            elif conv.category == ConventionCategory.ERROR_HANDLING:
                expected_pattern = extract_error_pattern_label(conv.rule)
                if not expected_pattern:
                    continue
                from contextpilot.indexing.convention_extractor import _ERROR_HANDLING_PATTERNS, _ERROR_PRONE_HINT

                if _ERROR_PRONE_HINT.search(code) and not _ERROR_HANDLING_PATTERNS[expected_pattern].search(code):
                    violations.append(
                        ConventionViolation(
                            convention=conv,
                            line=None,
                            excerpt=code.strip().splitlines()[0] if code.strip() else "",
                            suggestion=f"This code performs an error-prone operation without {expected_pattern}, "
                            f"which is the pattern used elsewhere in this codebase.",
                        )
                    )
        return violations

    def stats(self) -> IndexStats:
        return self.engine.stats()
