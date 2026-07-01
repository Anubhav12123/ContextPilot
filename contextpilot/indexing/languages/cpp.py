from __future__ import annotations

from tree_sitter import Node

from contextpilot.indexing.languages.base import BaseLanguageParser
from contextpilot.types import ChunkBoundary, Symbol, SymbolKind

_CLASS_LIKE = {"class_specifier", "struct_specifier"}


class CppParser(BaseLanguageParser):
    language_name = "cpp"
    symbol_node_types = {
        "function_definition": SymbolKind.FUNCTION,
        "class_specifier": SymbolKind.CLASS,
        "struct_specifier": SymbolKind.CLASS,
    }

    def extract_symbols(self, tree_root: Node, source: bytes, file_path: str) -> list[Symbol]:
        symbols: list[Symbol] = []
        self._walk(tree_root, source, file_path, parent=None, symbols=symbols)
        return symbols

    def _walk(self, node: Node, source: bytes, file_path: str, parent: str | None, symbols: list[Symbol]) -> None:
        for child in node.children:
            if child.type == "function_definition":
                symbols.append(self._func_symbol(child, source, file_path, parent))
            elif child.type in _CLASS_LIKE:
                name_node = child.child_by_field_name("name")
                name = self._node_text(name_node, source) if name_node else "<anonymous>"
                symbols.append(
                    Symbol(
                        name=name,
                        kind=SymbolKind.CLASS,
                        file_path=file_path,
                        start_line=child.start_point[0] + 1,
                        end_line=child.end_point[0] + 1,
                        signature=f"{'struct' if child.type == 'struct_specifier' else 'class'} {name}",
                        docstring=self._leading_comment(child, source),
                        language=self.language_name,
                        parent=parent,
                    )
                )
                body = child.child_by_field_name("body")
                if body is not None:
                    self._walk(body, source, file_path, name, symbols)
            elif child.type == "linkage_specification":
                self._walk(child, source, file_path, parent, symbols)
            elif child.type == "namespace_definition":
                name_node = child.child_by_field_name("name")
                ns_name = self._node_text(name_node, source) if name_node else parent
                body = child.child_by_field_name("body")
                if body is not None:
                    self._walk(body, source, file_path, ns_name, symbols)

    def _func_symbol(self, node: Node, source: bytes, file_path: str, parent: str | None) -> Symbol:
        declarator = node.child_by_field_name("declarator")
        name = self._extract_declarator_name(declarator, source) if declarator else "<anonymous>"
        return Symbol(
            name=name,
            kind=SymbolKind.METHOD if parent else SymbolKind.FUNCTION,
            file_path=file_path,
            start_line=node.start_point[0] + 1,
            end_line=node.end_point[0] + 1,
            signature=self._node_text(node, source).split("{")[0].strip(),
            docstring=self._leading_comment(node, source),
            language=self.language_name,
            parent=parent,
        )

    def _extract_declarator_name(self, node: Node, source: bytes) -> str:
        # function_declarator -> declarator (identifier / field_identifier / qualified_identifier)
        cursor = node
        while cursor is not None and cursor.type not in (
            "identifier",
            "field_identifier",
            "qualified_identifier",
            "operator_name",
        ):
            inner = cursor.child_by_field_name("declarator")
            if inner is None:
                break
            cursor = inner
        return self._node_text(cursor, source) if cursor is not None else "<anonymous>"

    def _leading_comment(self, node: Node, source: bytes) -> str | None:
        prev = node.prev_sibling
        if prev is not None and prev.type == "comment":
            return self._node_text(prev, source).strip("/*").strip()
        return None

    def get_chunk_boundaries(self, tree_root: Node, source: bytes) -> list[ChunkBoundary]:
        boundaries: list[ChunkBoundary] = []
        for child in tree_root.children:
            if child.type == "function_definition":
                declarator = child.child_by_field_name("declarator")
                name = self._extract_declarator_name(declarator, source) if declarator else None
                boundaries.append(
                    ChunkBoundary(
                        start_line=child.start_point[0] + 1,
                        end_line=child.end_point[0] + 1,
                        start_byte=child.start_byte,
                        end_byte=child.end_byte,
                        symbol_name=name,
                        symbol_kind=SymbolKind.FUNCTION,
                    )
                )
            elif child.type in _CLASS_LIKE:
                name_node = child.child_by_field_name("name")
                boundaries.append(
                    ChunkBoundary(
                        start_line=child.start_point[0] + 1,
                        end_line=child.end_point[0] + 1,
                        start_byte=child.start_byte,
                        end_byte=child.end_byte,
                        symbol_name=self._node_text(name_node, source) if name_node else None,
                        symbol_kind=SymbolKind.CLASS,
                    )
                )
        return boundaries
