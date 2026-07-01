from __future__ import annotations

from tree_sitter import Node

from contextpilot.indexing.languages.base import BaseLanguageParser
from contextpilot.types import ChunkBoundary, Symbol, SymbolKind

_TYPE_DECLS = {"class_declaration", "interface_declaration", "enum_declaration"}
_METHOD_DECLS = {"method_declaration", "constructor_declaration"}


class JavaParser(BaseLanguageParser):
    language_name = "java"
    symbol_node_types = {
        "class_declaration": SymbolKind.CLASS,
        "interface_declaration": SymbolKind.INTERFACE,
        "method_declaration": SymbolKind.METHOD,
        "constructor_declaration": SymbolKind.METHOD,
    }

    def extract_symbols(self, tree_root: Node, source: bytes, file_path: str) -> list[Symbol]:
        symbols: list[Symbol] = []
        self._walk(tree_root, source, file_path, parent=None, symbols=symbols)
        return symbols

    def _walk(self, node: Node, source: bytes, file_path: str, parent: str | None, symbols: list[Symbol]) -> None:
        for child in node.children:
            if child.type in _TYPE_DECLS:
                name = self._name(child, source)
                kind = SymbolKind.INTERFACE if child.type == "interface_declaration" else SymbolKind.CLASS
                symbols.append(
                    Symbol(
                        name=name,
                        kind=kind,
                        file_path=file_path,
                        start_line=child.start_point[0] + 1,
                        end_line=child.end_point[0] + 1,
                        signature=f"{child.type.replace('_declaration', '')} {name}",
                        docstring=self._leading_javadoc(child, source),
                        language=self.language_name,
                        parent=parent,
                    )
                )
                body = child.child_by_field_name("body")
                if body is not None:
                    self._walk(body, source, file_path, name, symbols)
            elif child.type in _METHOD_DECLS:
                symbols.append(self._method_symbol(child, source, file_path, parent))
            else:
                self._walk(child, source, file_path, parent, symbols)

    def _name(self, node: Node, source: bytes) -> str:
        name_node = node.child_by_field_name("name")
        return self._node_text(name_node, source) if name_node else "<anonymous>"

    def _method_symbol(self, node: Node, source: bytes, file_path: str, parent: str | None) -> Symbol:
        name = self._name(node, source)
        params = node.child_by_field_name("parameters")
        ret_type = node.child_by_field_name("type")
        ret_prefix = f"{self._node_text(ret_type, source)} " if ret_type else ""
        params_text = self._node_text(params, source) if params else "()"
        sig = f"{ret_prefix}{name}{params_text}"
        return Symbol(
            name=name,
            kind=SymbolKind.METHOD,
            file_path=file_path,
            start_line=node.start_point[0] + 1,
            end_line=node.end_point[0] + 1,
            signature=sig,
            docstring=self._leading_javadoc(node, source),
            language=self.language_name,
            parent=parent,
        )

    def _leading_javadoc(self, node: Node, source: bytes) -> str | None:
        prev = node.prev_sibling
        if prev is not None and prev.type == "block_comment":
            text = self._node_text(prev, source)
            if text.startswith("/**"):
                return text.strip("/*").strip()
        return None

    def get_chunk_boundaries(self, tree_root: Node, source: bytes) -> list[ChunkBoundary]:
        boundaries: list[ChunkBoundary] = []
        self._collect(tree_root, source, boundaries)
        return boundaries

    def _collect(self, node: Node, source: bytes, boundaries: list[ChunkBoundary]) -> None:
        for child in node.children:
            if child.type in _TYPE_DECLS:
                boundaries.append(
                    ChunkBoundary(
                        start_line=child.start_point[0] + 1,
                        end_line=child.end_point[0] + 1,
                        start_byte=child.start_byte,
                        end_byte=child.end_byte,
                        symbol_name=self._name(child, source),
                        symbol_kind=SymbolKind.CLASS,
                    )
                )
            else:
                self._collect(child, source, boundaries)
