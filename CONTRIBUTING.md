# Contributing to ContextPilot

Thanks for considering a contribution. ContextPilot is a young project and the
easiest way to have real impact is one of the three tracks below.

## Adding a new language

Language support lives in `contextpilot/indexing/languages/`. Each language
implements `BaseLanguageParser` (see `base.py`):

```python
class BaseLanguageParser(ABC):
    def extract_symbols(self, tree, source: bytes) -> list[Symbol]: ...
    def get_chunk_boundaries(self, tree, source: bytes) -> list[ChunkBoundary]: ...
    def detect_conventions(self, symbols: list[Symbol]) -> list[str]: ...
```

Steps:
1. Add the `tree-sitter` grammar dependency (via `tree-sitter-language-pack`,
   which already bundles 40+ grammars — check `pack.get_language("<lang>")`
   works before writing anything else).
2. Subclass `BaseLanguageParser`, implement the three methods (typically
   50-80 lines — copy `python.py` as a template).
3. Register the parser in `contextpilot/indexing/ast_parser.py`'s
   `LANGUAGE_PARSERS` map.
4. Add a fixture file under `tests/unit/fixtures/<language>/` and a test in
   `tests/unit/test_ast_parser.py` asserting symbol extraction.

## Adding a retriever

Retrievers live in `contextpilot/retrieval/`. A retriever takes a query and
returns `list[SearchResult]`. Register it in `query_router.py` with the
intent patterns that should route to it.

## Building the extension locally

```bash
cd extension
npm install
npm run build
```

Then in VS Code: `Run > Start Debugging` (uses `.vscode/launch.json`) to open
an Extension Development Host with ContextPilot loaded, or package it with
`npx vsce package` and install the `.vsix` manually.

## Development setup

```bash
python -m venv .venv && source .venv/bin/activate
make install
make test
```

## Good first issues

Issues labeled `good first issue` are scoped to a single file and don't
require understanding the full retrieval pipeline — a good place to start.

## Code style

- Python: `ruff` + `mypy`, enforced in CI (`make lint`, `make typecheck`).
- TypeScript: the extension's `tsconfig.json` runs in strict mode.
- All new retrieval or indexing logic needs a test — PRs without tests for
  new logic will be asked to add one before merge.
