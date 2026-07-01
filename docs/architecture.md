# ContextPilot Architecture

## Why it's local-first

The single constraint that shapes every other decision: ContextPilot must
work with zero configuration and zero required network calls. That rules
out cloud-first vector databases (need a connection, an account) and
API-key-required embeddings (need a key before the tool does anything).

- **ChromaDB** (embedded, persistent mode) for vector storage — no server
  process, one `pip install` and it works.
- **SQLite** (embedded) for symbols, conventions, git history, and bug
  patterns — same reasoning.
- **sentence-transformers** (`all-MiniLM-L6-v2` by default) for embeddings —
  runs on-device after the first model download. `ollama` (nomic-embed-text)
  and `openai` (text-embedding-3-small) are supported as opt-in alternatives
  via `CONTEXTPILOT_EMBEDDING_BACKEND`, matching the "local by default,
  cloud only if configured" rule.
- **Anthropic Claude** (optional, `ANTHROPIC_API_KEY`) improves diff
  summarization, convention phrasing, and RAG answers when configured — but
  every one of those code paths has a deterministic, non-LLM fallback path.
  Convention *detection* in particular is never LLM-dependent: it's always
  computed from measured regex/AST statistics over the sampled code, so the
  confidence and sample-size numbers are real regardless of whether an API
  key is present.

## Six layers

1. **Indexing** (`contextpilot/indexing/`) — `tree-sitter` AST parsing across
   7 languages (Python, TypeScript, JavaScript, Go, Rust, Java, C++),
   semantic chunking at function/class boundaries, content-hash-cached
   embeddings, git history processing, convention extraction, and a
   `watchdog` file-system watcher for incremental re-indexing on save.
2. **Storage** (`contextpilot/storage/`) — ChromaDB for chunk embeddings,
   SQLite for everything structured.
3. **Retrieval** (`contextpilot/retrieval/`) — hybrid dense + BM25 retrieval
   fused with Reciprocal Rank Fusion, then cross-encoder reranking. Plus
   five specialized retrievers (convention, architecture, bug, symbol, and
   the context injector) for intent-specific queries.
4. **MCP server** (`contextpilot/mcp_server/`) — exposes 8 tools over stdio
   using the official `mcp` Python SDK, so Claude Code, Cursor, and any
   other MCP client get the whole index automatically.
5. **FastAPI backend** (`contextpilot/api/`) — the same retrieval pipeline
   over REST, for the VS Code extension and any HTTP client.
6. **VS Code extension** (`extension/`) — TypeScript + React webview panels
   (Q&A, convention checker, architecture map), a status bar indicator, and
   a hover provider, all backed by the FastAPI layer.

## Why hybrid retrieval, and what it actually buys

Dense (embedding) retrieval is strong at semantic similarity — "how does
authentication work" finds auth-related code even without the literal word
"authentication." It's weak at exact identifier lookup: searching for
`process_webhook_payload` can return semantically-similar-but-wrong
functions instead of the one with that literal name. BM25 (sparse, keyword)
retrieval is the reverse. Reciprocal Rank Fusion combines the two without
needing to calibrate scores that live on different scales; a cross-encoder
then reranks the fused top-20 down to the top-5 actually returned, since
cross-encoders are too slow to run over the full index but cheap enough over
20 candidates.

### Measured, not assumed

`tests/eval/` is a hand-labeled (question, expected-source-file) benchmark
built from two real open-source repositories — [psf/requests](https://github.com/psf/requests)
and [pallets/flask](https://github.com/pallets/flask) — 24 questions total,
written by inspecting the actual module responsibilities in each codebase.
Run it yourself with `make eval`; it clones and indexes both repos on first
run and prints a live comparison table. The last run measured:

| Config              | Recall@5 | NDCG@5 |
|---------------------|---------:|-------:|
| dense-only          |    0.875 |  0.759 |
| hybrid (dense+BM25)  |    0.875 |  0.787 |
| hybrid + reranked    |    0.958 |  0.888 |

n=24 is small — enough to validate the design direction (reranking clearly
helps; hybrid improves ranking quality even where raw recall ties), not
enough to treat the third decimal place as precise. Grow `tests/eval/dataset.jsonl`
before citing a tighter number.

## What breaks at scale, and the mitigations already in place

- **Indexing time** on very large repos: mitigated by the content-hash
  embedding cache (`contextpilot/storage/cache.py`) and incremental
  re-indexing (only changed files are reprocessed, via `watchdog`).
- **ChromaDB memory** on very large indexes: ChromaDB's persistent mode
  already uses a disk-backed HNSW index rather than pure in-memory.
- **Retrieval precision** as the candidate pool grows: the hybrid+rerank
  pipeline's fusion step (`hybrid_retriever.py`) already narrows 50+50
  candidates down to 20 before the expensive reranking pass; metadata
  filtering by file path/language (`ChromaDB` `where` clauses, already wired
  in `VectorStore.query`) is the next lever if precision degrades further on
  a specific large codebase.
