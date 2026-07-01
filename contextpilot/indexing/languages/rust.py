from __future__ import annotations

from tree_sitter import Node

from contextpilot.indexing.languages.base import BaseLanguageParser
from contextpilot.types import ChunkBoundary, Symbol, SymbolKind

_TYPE_ITEMS = {
    "struct_item": "struct",
    "enum_item": "enum",
    "trait_item": "trait",
}


class RustParser(BaseLanguageParser):
    language_name = "rust"
    symbol_node_types = {
        "function_item": SymbolKind.FUNCTION,
        "struct_item": SymbolKind.CLASS,
        "enum_item": SymbolKind.CLASS,
        "trait_item": SymbolKind.CLASS,
        "impl_item": SymbolKind.CLASS,
    }

    def extract_symbols(self, tree_root: Node, source: bytes, file_path: str) -> list[Symbol]:
        symbols: list[Symbol] = []
        self._walk(tree_root, source, file_path, parent=None, symbols=symbols)
        return symbols

    def _walk(self, node: Node, source: bytes, file_path: str, parent: str | None, symbols: list[Symbol]) -> None:
        for child in node.children:
            if child.type == "function_item":
                symbols.append(self._func_symbol(child, source, file_path, parent))
            elif child.type in _TYPE_ITEMS:
                name_node = child.child_by_field_name("name")
                name = self._node_text(name_node, source) if name_node else "<anonymous>"
                symbols.append(
                    Symbol(
                        name=name,
                        kind=SymbolKind.CLASS,
                        file_path=file_path,
                        start_line=child.start_point[0] + 1,
                        end_line=child.end_point[0] + 1,
                        signature=f"{_TYPE_ITEMS[child.type]} {name}",
                        docstring=self._leading_doc_comment(child, source),
                        language=self.language_name,
                        parent=parent,
                    )
                )
            elif child.type == "impl_item":
                type_node = child.child_by_field_name("type")
                impl_target = self._node_text(type_node, source) if type_node else None
                body = child.child_by_field_name("body")
                if body is not None:
                    self._walk(body, source, file_path, impl_target, symbols)
            elif child.type == "mod_item":
                body = child.child_by_field_name("body")
                name_node = child.child_by_field_name("name")
                mod_name = self._node_text(name_node, source) if name_node else parent
                if body is not None:
                    self._walk(body, source, file_path, mod_name, symbols)

    def _func_symbol(self, node: Node, source: bytes, file_path: str, parent: str | None) -> Symbol:
        name_node = node.child_by_field_name("name")
        name = self._node_text(name_node, source) if name_node else "<anonymous>"
        params = node.child_by_field_name("parameters")
        return_type = node.child_by_field_name("return_type")
        sig = f"fn {name}{self._node_text(params, source) if params else '()'}"
        if return_type is not None:
            sig += f" -> {self._node_text(return_type, source)}"
        return Symbol(
            name=name,
            kind=SymbolKind.METHOD if parent else SymbolKind.FUNCTION,
            file_path=file_path,
            start_line=node.start_point[0] + 1,
            end_line=node.end_point[0] + 1,
            signature=sig,
            docstring=self._leading_doc_comment(node, source),
            language=self.language_name,
            parent=parent,
        )

    def _leading_doc_comment(self, node: Node, source: bytes) -> str | None:
        prev = node.prev_sibling
        comments: list[str] = []
        while prev is not None and prev.type == "line_comment":
            text = self._node_text(prev, source)
            if text.startswith("///") or text.startswith("//!"):
                comments.insert(0, text.lstrip("/!").strip())
            prev = prev.prev_sibling
        return " ".join(comments) if comments else None

    def get_chunk_boundaries(self, tree_root: Node, source: bytes) -> list[ChunkBoundary]:
        boundaries: list[ChunkBoundary] = []
        for child in tree_root.children:
            if child.type == "function_item" or child.type in _TYPE_ITEMS:
                name_node = child.child_by_field_name("name")
                boundaries.append(
                    ChunkBoundary(
                        start_line=child.start_point[0] + 1,
                        end_line=child.end_point[0] + 1,
                        start_byte=child.start_byte,
                        end_byte=child.end_byte,
                        symbol_name=self._node_text(name_node, source) if name_node else None,
                        symbol_kind=SymbolKind.FUNCTION if child.type == "function_item" else SymbolKind.CLASS,
                    )
                )
            elif child.type == "impl_item":
                boundaries.append(
                    ChunkBoundary(
                        start_line=child.start_point[0] + 1,
                        end_line=child.end_point[0] + 1,
                        start_byte=child.start_byte,
                        end_byte=child.end_byte,
                        symbol_name=None,
                        symbol_kind=SymbolKind.CLASS,
                    )
                )
        return boundaries
