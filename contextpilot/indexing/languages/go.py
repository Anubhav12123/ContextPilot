from __future__ import annotations

from tree_sitter import Node

from contextpilot.indexing.languages.base import BaseLanguageParser
from contextpilot.types import ChunkBoundary, Symbol, SymbolKind


class GoParser(BaseLanguageParser):
    language_name = "go"
    symbol_node_types = {
        "function_declaration": SymbolKind.FUNCTION,
        "method_declaration": SymbolKind.METHOD,
        "type_declaration": SymbolKind.CLASS,
    }

    def extract_symbols(self, tree_root: Node, source: bytes, file_path: str) -> list[Symbol]:
        symbols: list[Symbol] = []
        for child in tree_root.children:
            if child.type == "function_declaration":
                symbols.append(self._func_symbol(child, source, file_path, SymbolKind.FUNCTION))
            elif child.type == "method_declaration":
                symbols.append(self._func_symbol(child, source, file_path, SymbolKind.METHOD))
            elif child.type == "type_declaration":
                symbols.extend(self._type_symbols(child, source, file_path))
        return symbols

    def _func_symbol(self, node: Node, source: bytes, file_path: str, kind: SymbolKind) -> Symbol:
        name_node = node.child_by_field_name("name")
        name = self._node_text(name_node, source) if name_node else "<anonymous>"
        params = node.child_by_field_name("parameters")
        result = node.child_by_field_name("result")
        receiver = node.child_by_field_name("receiver")
        parent = None
        if receiver is not None:
            recv_text = self._node_text(receiver, source)
            parent = recv_text.strip("()").split()[-1].lstrip("*") if recv_text.strip("()") else None
        receiver_prefix = f"{self._node_text(receiver, source)} " if receiver else ""
        params_text = self._node_text(params, source) if params else "()"
        sig = f"func {receiver_prefix}{name}{params_text}"
        if result is not None:
            sig += f" {self._node_text(result, source)}"
        return Symbol(
            name=name,
            kind=kind,
            file_path=file_path,
            start_line=node.start_point[0] + 1,
            end_line=node.end_point[0] + 1,
            signature=sig,
            docstring=self._leading_comment(node, source),
            language=self.language_name,
            parent=parent,
        )

    def _type_symbols(self, node: Node, source: bytes, file_path: str) -> list[Symbol]:
        out = []
        for spec in node.children:
            if spec.type != "type_spec":
                continue
            name_node = spec.child_by_field_name("name")
            type_node = spec.child_by_field_name("type")
            name = self._node_text(name_node, source) if name_node else "<anonymous>"
            kind_word = "struct" if type_node is not None and type_node.type == "struct_type" else "type"
            out.append(
                Symbol(
                    name=name,
                    kind=SymbolKind.CLASS,
                    file_path=file_path,
                    start_line=node.start_point[0] + 1,
                    end_line=node.end_point[0] + 1,
                    signature=f"{kind_word} {name}",
                    docstring=self._leading_comment(node, source),
                    language=self.language_name,
                    parent=None,
                )
            )
        return out

    def _leading_comment(self, node: Node, source: bytes) -> str | None:
        prev = node.prev_sibling
        if prev is not None and prev.type == "comment":
            return self._node_text(prev, source).lstrip("/").strip()
        return None

    def get_chunk_boundaries(self, tree_root: Node, source: bytes) -> list[ChunkBoundary]:
        boundaries: list[ChunkBoundary] = []
        for child in tree_root.children:
            if child.type in ("function_declaration", "method_declaration", "type_declaration"):
                name_node = None
                if child.type == "type_declaration":
                    spec = next((c for c in child.children if c.type == "type_spec"), None)
                    name_node = spec.child_by_field_name("name") if spec else None
                else:
                    name_node = child.child_by_field_name("name")
                boundaries.append(
                    ChunkBoundary(
                        start_line=child.start_point[0] + 1,
                        end_line=child.end_point[0] + 1,
                        start_byte=child.start_byte,
                        end_byte=child.end_byte,
                        symbol_name=self._node_text(name_node, source) if name_node else None,
                        symbol_kind=SymbolKind.FUNCTION if child.type != "type_declaration" else SymbolKind.CLASS,
                    )
                )
        return boundaries
