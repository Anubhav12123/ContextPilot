"""Main indexing orchestrator. Ties together file discovery, AST parsing,
semantic chunking, embedding, git history processing, convention
extraction, and README/doc indexing into one `IndexingEngine.full_index()` /
`IndexingEngine.incremental_index()` call.
"""

from __future__ import annotations

import hashlib
import re
import time
from collections.abc import Callable
from pathlib import Path

from contextpilot.config import Settings, ensure_repo_data_dir, get_settings, sqlite_path
from contextpilot.exceptions import ParseError
from contextpilot.indexing.ast_parser import parse_file
from contextpilot.indexing.chunker import chunk_file
from contextpilot.indexing.convention_extractor import extract_conventions
from contextpilot.indexing.embedder import CachedEmbedder, build_backend
from contextpilot.indexing.file_walker import discover_files
from contextpilot.indexing.git_processor import GitProcessor
from contextpilot.storage.sqlite_store import SQLiteStore
from contextpilot.storage.vector_store import VectorStore
from contextpilot.types import ArchitectureEntry, CodeChunk, IndexStats

DOC_EXTENSIONS = {".md", ".rst", ".txt"}
_HEADING_RE = re.compile(r"^(#{1,3})\s+(.*)$", re.MULTILINE)


def _file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class IndexingEngine:
    def __init__(self, repo_root: Path, settings: Settings | None = None):
        self.repo_root = repo_root.resolve()
        self.settings = settings or get_settings()
        ensure_repo_data_dir(self.repo_root)
        self.store = SQLiteStore(sqlite_path(self.repo_root))
        self.vector_store = VectorStore(self.repo_root / ".contextpilot" / "chroma")
        self._embedder: CachedEmbedder | None = None

    @property
    def embedder(self) -> CachedEmbedder:
        if self._embedder is None:
            backend = build_backend(self.settings)
            self._embedder = CachedEmbedder(backend, self.store.conn)
        return self._embedder

    # -- full / incremental indexing -----------------------------------------

    def full_index(self, progress: Callable[[str], None] | None = None) -> IndexStats:
        progress = progress or (lambda msg: None)
        files = discover_files(self.repo_root)
        progress(f"discovered {len(files)} source files")

        changed_paths = set()
        seen_paths = set()
        for f in files:
            seen_paths.add(f.relative_path)
            content_hash = _file_hash(Path(f.path))
            if self.store.get_file_hash(f.relative_path) != content_hash:
                changed_paths.add(f.relative_path)

        removed_paths = self.store.all_indexed_files() - seen_paths
        for rel_path in removed_paths:
            self._remove_file(rel_path)
        progress(f"{len(changed_paths)} changed, {len(removed_paths)} removed since last index")

        all_new_chunks: list[CodeChunk] = []
        for rel_path in changed_paths:
            abs_path = str(self.repo_root / rel_path)
            try:
                chunks = self._index_single_file(abs_path, rel_path)
                all_new_chunks.extend(chunks)
            except ParseError as e:
                progress(f"skipping {rel_path}: {e}")

        if all_new_chunks:
            self._embed_and_store(all_new_chunks, progress)

        self._process_git_history(progress)
        self._index_docs(progress)
        self._extract_all_conventions(progress)

        return self.stats()

    def incremental_index(self, changed_abs_paths: set[str], progress: Callable[[str], None] | None = None) -> IndexStats:
        progress = progress or (lambda msg: None)
        all_new_chunks: list[CodeChunk] = []
        for abs_path in changed_abs_paths:
            path = Path(abs_path)
            if not path.exists():
                rel_path = str(path.relative_to(self.repo_root)) if self._is_within_repo(path) else None
                if rel_path:
                    self._remove_file(rel_path)
                continue
            if not self._is_within_repo(path):
                continue
            rel_path = str(path.relative_to(self.repo_root))
            new_hash = _file_hash(path)
            if self.store.get_file_hash(rel_path) == new_hash:
                continue
            try:
                chunks = self._index_single_file(abs_path, rel_path)
                all_new_chunks.extend(chunks)
            except ParseError as e:
                progress(f"skipping {rel_path}: {e}")

        if all_new_chunks:
            self._embed_and_store(all_new_chunks, progress)
        return self.stats()

    def _is_within_repo(self, path: Path) -> bool:
        try:
            path.relative_to(self.repo_root)
            return True
        except ValueError:
            return False

    def _index_single_file(self, abs_path: str, rel_path: str) -> list[CodeChunk]:
        parsed = parse_file(abs_path)
        # Symbols carry `parsed.file_path` (absolute, since tree-sitter needs a
        # real path to read) — rewrite to the repo-relative path so stored
        # data is portable and matches chunk/commit file paths.
        symbols = [s.model_copy(update={"file_path": rel_path}) for s in parsed.symbols()]
        chunks = chunk_file(parsed, rel_path)

        self.vector_store.delete_for_file(rel_path)
        chunk_id_by_symbol = {c.symbol_name: c.chunk_id for c in chunks if c.symbol_name}
        self.store.upsert_symbols(rel_path, symbols, chunk_id_by_symbol)
        self.store.mark_file_indexed(rel_path, _file_hash(Path(abs_path)), parsed.language)
        return chunks

    def _remove_file(self, rel_path: str) -> None:
        self.vector_store.delete_for_file(rel_path)
        self.store.delete_symbols_for_file(rel_path)
        self.store.remove_indexed_file(rel_path)

    def _embed_and_store(self, chunks: list[CodeChunk], progress: Callable[[str], None]) -> None:
        texts = [c.content for c in chunks]
        embeddings, hits, misses = self.embedder.embed_chunks(texts)
        progress(f"embedded {len(chunks)} chunks ({hits} cache hits, {misses} newly computed)")
        self.vector_store.upsert_chunks(chunks, embeddings)

    # -- git history ----------------------------------------------------------

    def _process_git_history(self, progress: Callable[[str], None], limit: int = 1000) -> None:
        try:
            processor = GitProcessor(self.repo_root)
        except ValueError:
            progress("not a git repository, skipping git history processing")
            return
        if not processor.is_available():
            progress("git repository has no commits yet, skipping git history processing")
            return

        known = self.store.known_commit_hashes()
        new_commits = list(processor.iter_commits(limit=limit, skip_hashes=known))
        for commit in new_commits:
            self.store.upsert_commit(commit)
        bugs = processor.detect_bug_patterns(new_commits)
        for bug in bugs:
            self.store.insert_bug_pattern(bug)
        progress(f"processed {len(new_commits)} new commits, detected {len(bugs)} bug-fix patterns")

    # -- docs / README ---------------------------------------------------------

    def _index_docs(self, progress: Callable[[str], None]) -> None:
        count = 0
        for path in self.repo_root.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in DOC_EXTENSIONS:
                continue
            if ".contextpilot" in path.parts or ".git" in path.parts or "node_modules" in path.parts:
                continue
            rel_path = str(path.relative_to(self.repo_root))
            text = path.read_text(errors="replace")
            sections = self._split_into_sections(text)
            for heading, body in sections:
                if not body.strip():
                    continue
                self.store.insert_architecture_entry(
                    ArchitectureEntry(
                        file_or_module=heading or rel_path,
                        source="readme" if path.name.lower().startswith("readme") else "docs",
                        text=body.strip()[:2000],
                        timestamp=time.time(),
                    )
                )
                count += 1
        progress(f"indexed {count} documentation sections")

    @staticmethod
    def _split_into_sections(text: str) -> list[tuple[str, str]]:
        matches = list(_HEADING_RE.finditer(text))
        if not matches:
            return [("", text)]
        sections = []
        for i, m in enumerate(matches):
            start = m.end()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            sections.append((m.group(2).strip(), text[start:end]))
        return sections

    # -- conventions -------------------------------------------------------------

    def _extract_all_conventions(self, progress: Callable[[str], None]) -> None:
        languages = self.store.distinct_languages()
        all_conventions = []
        for language in languages:
            symbols = self.store.all_symbols_for_language(language)
            sample = self.vector_store.get_all_documents()
            lang_chunks = [
                CodeChunk(
                    chunk_id=r.chunk_id,
                    file_path=r.file_path,
                    language=r.language,
                    content=r.content,
                    start_line=r.start_line,
                    end_line=r.end_line,
                    symbol_name=r.symbol_name,
                    content_hash="",
                )
                for r in sample
                if r.language == language
            ][: self.settings.convention_sample_size]
            conventions = extract_conventions(symbols, lang_chunks, language)
            all_conventions.extend(conventions)
        self.store.replace_conventions(all_conventions)
        progress(f"extracted {len(all_conventions)} conventions across {len(languages)} language(s)")

    # -- stats --------------------------------------------------------------

    def stats(self) -> IndexStats:
        return IndexStats(
            file_count=self.store.file_count(),
            chunk_count=self.vector_store.count(),
            symbol_count=self.store.symbol_count(),
            convention_count=self.store.convention_count(),
            commit_count=self.store.commit_count(),
            bug_pattern_count=self.store.bug_pattern_count(),
            last_indexed_at=time.time(),
            index_health="healthy" if self.store.file_count() > 0 else "empty",
        )
