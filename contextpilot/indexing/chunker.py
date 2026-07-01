"""Semantic chunking: split a parsed file into one chunk per function/class/
module-level block, using the AST-derived boundaries from the language
parser — never at a fixed token count. This is what keeps every retrieved
chunk a complete, coherent unit instead of a truncated fragment of a
function (see docs/architecture.md for the retrieval-quality rationale).
"""

from __future__ import annotations

import hashlib

from contextpilot.indexing.ast_parser import ParsedFile
from contextpilot.types import CodeChunk


def _hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _chunk_id(file_path: str, start_line: int, end_line: int, symbol_name: str | None) -> str:
    key = f"{file_path}:{start_line}-{end_line}:{symbol_name or ''}"
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]


def chunk_file(parsed: ParsedFile, relative_path: str, min_module_chunk_lines: int = 2) -> list[CodeChunk]:
    """Returns one CodeChunk per top-level function/class, plus one chunk
    for any remaining module-level code (imports, constants, top-level
    statements) that isn't inside a boundary — as long as it's non-trivial.
    """
    boundaries = parsed.chunk_boundaries()
    source_text = parsed.source.decode("utf-8", errors="replace")
    lines = source_text.splitlines(keepends=True)

    chunks: list[CodeChunk] = []
    covered_lines: set[int] = set()

    for b in sorted(boundaries, key=lambda x: x.start_line):
        content = parsed.source[b.start_byte : b.end_byte].decode("utf-8", errors="replace")
        if not content.strip():
            continue
        chunks.append(
            CodeChunk(
                chunk_id=_chunk_id(relative_path, b.start_line, b.end_line, b.symbol_name),
                file_path=relative_path,
                language=parsed.language,
                content=content,
                start_line=b.start_line,
                end_line=b.end_line,
                symbol_name=b.symbol_name,
                symbol_kind=b.symbol_kind,
                content_hash=_hash(content),
            )
        )
        covered_lines.update(range(b.start_line, b.end_line + 1))

    leftover_line_nums = [i + 1 for i in range(len(lines)) if (i + 1) not in covered_lines]
    if len(leftover_line_nums) >= min_module_chunk_lines:
        leftover_content = "".join(
            lines[i] for i in range(len(lines)) if (i + 1) not in covered_lines
        )
        if leftover_content.strip():
            first_line = leftover_line_nums[0]
            last_line = leftover_line_nums[-1]
            chunks.append(
                CodeChunk(
                    chunk_id=_chunk_id(relative_path, first_line, last_line, "__module__"),
                    file_path=relative_path,
                    language=parsed.language,
                    content=leftover_content,
                    start_line=first_line,
                    end_line=last_line,
                    symbol_name=None,
                    symbol_kind=None,
                    content_hash=_hash(leftover_content),
                )
            )

    if not chunks and source_text.strip():
        chunks.append(
            CodeChunk(
                chunk_id=_chunk_id(relative_path, 1, len(lines), "__file__"),
                file_path=relative_path,
                language=parsed.language,
                content=source_text,
                start_line=1,
                end_line=len(lines),
                symbol_name=None,
                symbol_kind=None,
                content_hash=_hash(source_text),
            )
        )

    return chunks


def trim_to_token_budget(content: str, max_tokens: int, chars_per_token: float = 4.0) -> str:
    """Cheap, dependency-free token estimate (chars/4) used only to keep the
    context-injection bundle under budget — not for billing accuracy.
    """
    max_chars = int(max_tokens * chars_per_token)
    if len(content) <= max_chars:
        return content
    return content[:max_chars] + "\n# ... [truncated to fit context budget] ..."
