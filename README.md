# ContextPilot

**AI-powered codebase memory and intelligent context engine.**

ContextPilot gives every AI coding assistant — Claude Code, Cursor, GitHub
Copilot, Continue.dev, Zed AI — permanent memory of your codebase: your
naming conventions, your architecture decisions, the bugs you've already
fixed, and the code patterns that make your project *yours*. It ships as an
[MCP](https://modelcontextprotocol.io) server, a CLI, and a VS Code
extension, all backed by one local-first Python engine.

<!-- Badges become live once published — do not fabricate numbers before then. -->
[![PyPI](https://img.shields.io/pypi/v/contextpilot)](https://pypi.org/project/contextpilot/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![CI](https://github.com/Anubhav12123/contextpilot/actions/workflows/ci.yml/badge.svg)](https://github.com/Anubhav12123/contextpilot/actions/workflows/ci.yml)

## Why

AI coding assistants operate entirely within a context window. Every new
session, they know nothing about your project:

- **Convention blindness** — generated code violates your team's naming and
  error-handling patterns because the model has never seen your codebase.
- **Architecture amnesia** — "why is this module structured this way?" has
  no answer because the decision lives in a Slack thread, not the code.
- **Bug repetition** — the same class of bug gets reintroduced because
  nothing remembers it was already fixed once.
- **Context tax** — you spend 15-30 minutes per session pasting the right
  files into the prompt.

ContextPilot builds a queryable memory layer over your actual codebase, git
history, and PR descriptions, and exposes it to any AI tool via MCP.

## Install

```bash
pip install contextpilot
```

Fully local by default — indexing, embeddings, and storage all run on your
machine with **zero network calls** and zero required API keys.

## Quick start

```bash
# Index the current repo (builds the local vector + symbol index)
contextpilot index .

# Ask a natural-language question, grounded in your actual code
contextpilot ask "why is the payment module split into two classes?"

# Check a file against conventions extracted from the rest of the codebase
contextpilot check src/api/users.py

# Find similar code patterns already in the repo
contextpilot similar "try/except pattern for database errors"
```

### Connect to Claude Code (or any MCP client)

Add one entry to your MCP config:

```json
{
  "mcpServers": {
    "contextpilot": {
      "command": "contextpilot",
      "args": ["serve", "--mcp"]
    }
  }
}
```

Claude Code now has 8 tools for querying your codebase's memory —
`search_codebase`, `get_conventions`, `get_architecture_decision`,
`find_similar_bugs`, `get_symbol_context`, `inject_context`,
`check_conventions`, `index_status`.

### VS Code extension

Install "ContextPilot" from the VS Code Marketplace. It indexes the open
workspace on first run and adds a sidebar with codebase Q&A, a convention
checker, and an architecture map — zero configuration required.

## How it works

Six layers, all local-first:

1. **Indexing engine** — `tree-sitter` AST parsing across 7 languages,
   semantic chunking at function/class boundaries (not fixed token windows),
   content-hash-cached embeddings, incremental re-indexing on file save.
2. **Storage** — embedded ChromaDB (vectors) + SQLite (symbols, conventions,
   git history, bug patterns). No server to run, no account to create.
3. **Retrieval** — hybrid dense + BM25 sparse retrieval fused with
   Reciprocal Rank Fusion, then cross-encoder reranking.
4. **MCP server** — exposes the whole index to any MCP-compatible AI tool.
5. **FastAPI backend** — same retrieval pipeline, served over REST for the
   VS Code extension and any other HTTP client.
6. **VS Code extension** — Q&A panel, convention checker, architecture map,
   hover provider, all backed by the FastAPI layer above.

See [`docs/architecture.md`](docs/architecture.md) for the full design,
including the evaluation methodology behind the retrieval quality numbers.

## Evaluation

Retrieval quality is measured with Recall@5 and NDCG@5 against a hand-labeled
(question, expected-source-file) dataset built from two real open-source
repos ([psf/requests](https://github.com/psf/requests) and
[pallets/flask](https://github.com/pallets/flask)) — see
[`tests/eval/`](tests/eval/). Last measured run (n=24 questions):

| Config              | Recall@5 | NDCG@5 |
|---------------------|---------:|-------:|
| dense-only          |    0.875 |  0.759 |
| hybrid (dense+BM25)  |    0.875 |  0.787 |
| hybrid + reranked    |    0.958 |  0.888 |

Run it yourself:

```bash
make eval
```

The script clones and indexes both repos on first run and prints a live
comparison table — the numbers are computed, not hardcoded, and will differ
slightly run to run and repo to repo. See [`docs/architecture.md`](docs/architecture.md#measured-not-assumed)
for methodology and caveats (n=24 is a starting point, not a tight bound).

## Development

```bash
git clone https://github.com/Anubhav12123/contextpilot
cd contextpilot
python -m venv .venv && source .venv/bin/activate
make install
make test
```

See [`CONTRIBUTING.md`](CONTRIBUTING.md) for how to add a language parser or
a new retriever.

## Pricing

| Tier | Price | Included |
|---|---|---|
| Free / Open Source | Free forever | Full local indexing, MCP server, CLI, VS Code extension, local embeddings |
| Pro (planned) | $9/mo | Cloud sync, team sharing, hosted embeddings, unlimited repos |
| Team (planned) | $29/user/mo | Shared team index, GitHub integration, Slack bot, analytics |

## License

MIT — see [LICENSE](LICENSE).
