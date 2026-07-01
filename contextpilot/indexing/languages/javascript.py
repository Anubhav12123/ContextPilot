from __future__ import annotations

from tree_sitter import Node

from contextpilot.indexing.languages.base import BaseLanguageParser
from contextpilot.types import ChunkBoundary, Symbol, SymbolKind

_FUNCTION_LIKE = {"function_declaration", "generator_function_declaration"}
_ASSIGNABLE_VALUE_TYPES = {"arrow_function", "function", "function_expression"}


class JavaScriptParser(BaseLanguageParser):
    language_name = "javascript"
    symbol_node_types = {
        "function_declaration": SymbolKind.FUNCTION,
        "class_declaration": SymbolKind.CLASS,
        "method_definition": SymbolKind.METHOD,
    }

    def extract_symbols(self, tree_root: Node, source: bytes, file_path: str) -> list[Symbol]:
        symbols: list[Symbol] = []
        self._walk(tree_root, source, file_path, parent=None, symbols=symbols)
        return symbols

    def _unwrap_export(self, node: Node) -> Node:
        if node.type == "export_statement":
            decl = node.child_by_field_name("declaration")
            if decl is not None:
                return decl
        return node

    def _walk(self, node: Node, source: bytes, file_path: str, parent: str | None, symbols: list[Symbol]) -> None:
        for raw_child in node.children:
            self._dispatch_child(raw_child, source, file_path, parent, symbols)

    def _dispatch_child(
        self, raw_child: Node, source: bytes, file_path: str, parent: str | None, symbols: list[Symbol]
    ) -> bool:
        """Handle one child node. Returns True if it was recognized (so
        subclasses know not to fall through to their own handling)."""
        child = self._unwrap_export(raw_child)

        if child.type in _FUNCTION_LIKE:
            symbols.append(self._func_symbol(child, source, file_path, parent, SymbolKind.FUNCTION))
            body = child.child_by_field_name("body")
            if body is not None:
                self._walk(body, source, file_path, self._name(child, source), symbols)
            return True

        if child.type == "class_declaration":
            symbols.append(self._class_symbol(child, source, file_path, parent))
            body = child.child_by_field_name("body")
            if body is not None:
                self._walk(body, source, file_path, self._name(child, source), symbols)
            return True

        if child.type == "method_definition":
            symbols.append(self._func_symbol(child, source, file_path, parent, SymbolKind.METHOD))
            return True

        if child.type in ("lexical_declaration", "variable_declaration"):
            for declarator in child.children:
                if declarator.type != "variable_declarator":
                    continue
                value = declarator.child_by_field_name("value")
                if value is not None and value.type in _ASSIGNABLE_VALUE_TYPES:
                    name_node = declarator.child_by_field_name("name")
                    name = self._node_text(name_node, source) if name_node else "<anonymous>"
                    symbols.append(
                        self._func_symbol(
                            value, source, file_path, parent, SymbolKind.FUNCTION, override_name=name, span_node=declarator
                        )
                    )
                    body = value.child_by_field_name("body")
                    if body is not None:
                        self._walk(body, source, file_path, name, symbols)
            return True

        self._walk(raw_child, source, file_path, parent, symbols)
        return False

    def _name(self, node: Node, source: bytes) -> str:
        name_node = node.child_by_field_name("name")
        return self._node_text(name_node, source) if name_node else "<anonymous>"

    def _func_symbol(
        self,
        node: Node,
        source: bytes,
        file_path: str,
        parent: str | None,
        kind: SymbolKind,
        override_name: str | None = None,
        span_node: Node | None = None,
    ) -> Symbol:
        span = span_node or node
        name = override_name or self._name(node, source)
        params = node.child_by_field_name("parameters")
        sig_prefix = "async " if self._has_async(node, source) else ""
        sig = f"{sig_prefix}function {name}{self._node_text(params, source) if params else '()'}"
        return Symbol(
            name=name,
            kind=kind,
            file_path=file_path,
            start_line=span.start_point[0] + 1,
            end_line=span.end_point[0] + 1,
            signature=sig,
            docstring=self._leading_jsdoc(span, source),
            language=self.language_name,
            parent=parent,
        )

    def _class_symbol(self, node: Node, source: bytes, file_path: str, parent: str | None) -> Symbol:
        name = self._name(node, source)
        heritage = node.child_by_field_name("superclass")
        sig = f"class {name}" + (f" extends {self._node_text(heritage, source)}" if heritage else "")
        return Symbol(
            name=name,
            kind=SymbolKind.CLASS,
            file_path=file_path,
            start_line=node.start_point[0] + 1,
            end_line=node.end_point[0] + 1,
            signature=sig,
            docstring=self._leading_jsdoc(node, source),
            language=self.language_name,
            parent=parent,
        )

    @staticmethod
    def _has_async(node: Node, source: bytes) -> bool:
        return any(c.type == "async" for c in node.children)

    def _leading_jsdoc(self, node: Node, source: bytes) -> str | None:
        prev = node.prev_sibling
        if prev is not None and prev.type == "comment":
            text = self._node_text(prev, source)
            if text.startswith("/**"):
                return text.strip("/*").strip()
        return None

    def get_chunk_boundaries(self, tree_root: Node, source: bytes) -> list[ChunkBoundary]:
        boundaries: list[ChunkBoundary] = []
        for raw_child in tree_root.children:
            child = self._unwrap_export(raw_child)
            if child.type in _FUNCTION_LIKE or child.type == "class_declaration":
                kind = SymbolKind.CLASS if child.type == "class_declaration" else SymbolKind.FUNCTION
                boundaries.append(
                    ChunkBoundary(
                        start_line=raw_child.start_point[0] + 1,
                        end_line=raw_child.end_point[0] + 1,
                        start_byte=raw_child.start_byte,
                        end_byte=raw_child.end_byte,
                        symbol_name=self._name(child, source),
                        symbol_kind=kind,
                    )
                )
            elif child.type in ("lexical_declaration", "variable_declaration"):
                for declarator in child.children:
                    if declarator.type != "variable_declarator":
                        continue
                    value = declarator.child_by_field_name("value")
                    if value is not None and value.type in _ASSIGNABLE_VALUE_TYPES:
                        name_node = declarator.child_by_field_name("name")
                        name = self._node_text(name_node, source) if name_node else "<anonymous>"
                        boundaries.append(
                            ChunkBoundary(
                                start_line=raw_child.start_point[0] + 1,
                                end_line=raw_child.end_point[0] + 1,
                                start_byte=raw_child.start_byte,
                                end_byte=raw_child.end_byte,
                                symbol_name=name,
                                symbol_kind=SymbolKind.FUNCTION,
                            )
                        )
        return boundaries
