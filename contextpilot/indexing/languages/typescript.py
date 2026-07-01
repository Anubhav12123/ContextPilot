from __future__ import annotations

from tree_sitter import Node

from contextpilot.indexing.languages.javascript import JavaScriptParser
from contextpilot.types import ChunkBoundary, Symbol, SymbolKind


class TypeScriptParser(JavaScriptParser):
    """TypeScript adds interfaces and type aliases on top of the JS grammar;
    everything else (functions, classes, methods) is structurally the same.
    """

    language_name = "typescript"

    def _dispatch_child(
        self, raw_child: Node, source: bytes, file_path: str, parent: str | None, symbols: list[Symbol]
    ) -> bool:
        child = self._unwrap_export(raw_child)
        if child.type == "interface_declaration":
            symbols.append(self._interface_symbol(child, source, file_path, parent))
            return True
        if child.type == "type_alias_declaration":
            symbols.append(self._type_alias_symbol(child, source, file_path, parent))
            return True
        return super()._dispatch_child(raw_child, source, file_path, parent, symbols)

    def _interface_symbol(self, node: Node, source: bytes, file_path: str, parent: str | None) -> Symbol:
        name = self._name(node, source)
        return Symbol(
            name=name,
            kind=SymbolKind.INTERFACE,
            file_path=file_path,
            start_line=node.start_point[0] + 1,
            end_line=node.end_point[0] + 1,
            signature=f"interface {name}",
            docstring=self._leading_jsdoc(node, source),
            language=self.language_name,
            parent=parent,
        )

    def _type_alias_symbol(self, node: Node, source: bytes, file_path: str, parent: str | None) -> Symbol:
        name = self._name(node, source)
        return Symbol(
            name=name,
            kind=SymbolKind.INTERFACE,
            file_path=file_path,
            start_line=node.start_point[0] + 1,
            end_line=node.end_point[0] + 1,
            signature=f"type {name}",
            docstring=self._leading_jsdoc(node, source),
            language=self.language_name,
            parent=parent,
        )

    def get_chunk_boundaries(self, tree_root: Node, source: bytes) -> list[ChunkBoundary]:
        boundaries = super().get_chunk_boundaries(tree_root, source)
        for raw_child in tree_root.children:
            child = self._unwrap_export(raw_child)
            if child.type in ("interface_declaration", "type_alias_declaration"):
                boundaries.append(
                    ChunkBoundary(
                        start_line=raw_child.start_point[0] + 1,
                        end_line=raw_child.end_point[0] + 1,
                        start_byte=raw_child.start_byte,
                        end_byte=raw_child.end_byte,
                        symbol_name=self._name(child, source),
                        symbol_kind=SymbolKind.INTERFACE,
                    )
                )
        return boundaries
