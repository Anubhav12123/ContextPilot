from __future__ import annotations

import re

from tree_sitter import Node

from contextpilot.indexing.languages.base import BaseLanguageParser
from contextpilot.types import ChunkBoundary, Symbol, SymbolKind

_SNAKE_CASE = re.compile(r"^_{0,2}[a-z0-9]+(_[a-z0-9]+)*_{0,2}$")


class PythonParser(BaseLanguageParser):
    language_name = "python"
    symbol_node_types = {
        "function_definition": SymbolKind.FUNCTION,
        "class_definition": SymbolKind.CLASS,
    }

    def extract_symbols(self, tree_root: Node, source: bytes, file_path: str) -> list[Symbol]:
        symbols: list[Symbol] = []
        self._walk(tree_root, source, file_path, parent=None, symbols=symbols)
        return symbols

    def _walk(
        self,
        node: Node,
        source: bytes,
        file_path: str,
        parent: str | None,
        symbols: list[Symbol],
    ) -> None:
        for child in node.children:
            target = child
            # `@decorator\ndef f(): ...` wraps the def in decorated_definition
            if child.type == "decorated_definition":
                inner = child.child_by_field_name("definition")
                if inner is not None:
                    target = inner

            if target.type == "function_definition":
                symbols.append(self._function_symbol(target, source, file_path, parent, is_method=parent is not None))
                body = target.child_by_field_name("body")
                if body is not None:
                    self._walk(body, source, file_path, parent=self._name(target, source), symbols=symbols)
            elif target.type == "class_definition":
                symbols.append(self._class_symbol(target, source, file_path, parent))
                body = target.child_by_field_name("body")
                if body is not None:
                    self._walk(body, source, file_path, parent=self._name(target, source), symbols=symbols)
            else:
                self._walk(child, source, file_path, parent, symbols)

    def _name(self, node: Node, source: bytes) -> str:
        name_node = node.child_by_field_name("name")
        return self._node_text(name_node, source) if name_node else "<anonymous>"

    def _function_symbol(
        self, node: Node, source: bytes, file_path: str, parent: str | None, is_method: bool
    ) -> Symbol:
        name = self._name(node, source)
        params = node.child_by_field_name("parameters")
        return_type = node.child_by_field_name("return_type")
        sig = f"def {name}{self._node_text(params, source) if params else '()'}"
        if return_type is not None:
            sig += f" -> {self._node_text(return_type, source)}"
        return Symbol(
            name=name,
            kind=SymbolKind.METHOD if is_method else SymbolKind.FUNCTION,
            file_path=file_path,
            start_line=node.start_point[0] + 1,
            end_line=node.end_point[0] + 1,
            signature=sig,
            docstring=self._docstring(node, source),
            language=self.language_name,
            parent=parent,
        )

    def _class_symbol(self, node: Node, source: bytes, file_path: str, parent: str | None) -> Symbol:
        name = self._name(node, source)
        bases = node.child_by_field_name("superclasses")
        sig = f"class {name}{self._node_text(bases, source) if bases else ''}"
        return Symbol(
            name=name,
            kind=SymbolKind.CLASS,
            file_path=file_path,
            start_line=node.start_point[0] + 1,
            end_line=node.end_point[0] + 1,
            signature=sig,
            docstring=self._docstring(node, source),
            language=self.language_name,
            parent=parent,
        )

    def _docstring(self, def_node: Node, source: bytes) -> str | None:
        body = def_node.child_by_field_name("body")
        if body is None or body.child_count == 0:
            return None
        first = body.children[0]
        # Depending on tree-sitter-python's version, a bare string statement
        # is either its own "string" node or wrapped in "expression_statement".
        expr = first
        if first.type == "expression_statement" and first.child_count > 0:
            expr = first.children[0]
        if expr.type == "string":
            text = self._node_text(expr, source)
            return text.strip("\"'").strip()
        return None

    def get_chunk_boundaries(self, tree_root: Node, source: bytes) -> list[ChunkBoundary]:
        boundaries: list[ChunkBoundary] = []
        self._collect_boundaries(tree_root, source, boundaries, top_level=True)
        return boundaries

    def _collect_boundaries(
        self, node: Node, source: bytes, boundaries: list[ChunkBoundary], top_level: bool
    ) -> None:
        for child in node.children:
            target = child
            if child.type == "decorated_definition":
                inner = child.child_by_field_name("definition")
                target = inner if inner is not None else child

            if top_level and target.type in ("function_definition", "class_definition"):
                kind = SymbolKind.CLASS if target.type == "class_definition" else SymbolKind.FUNCTION
                boundaries.append(
                    ChunkBoundary(
                        start_line=child.start_point[0] + 1,
                        end_line=child.end_point[0] + 1,
                        start_byte=child.start_byte,
                        end_byte=child.end_byte,
                        symbol_name=self._name(target, source),
                        symbol_kind=kind,
                    )
                )
            elif top_level:
                self._collect_boundaries(child, source, boundaries, top_level=True)

    def detect_conventions(self, symbols: list[Symbol]) -> list[str]:
        hints = []
        funcs = [s for s in symbols if s.kind in (SymbolKind.FUNCTION, SymbolKind.METHOD)]
        if funcs:
            snake = sum(1 for s in funcs if _SNAKE_CASE.match(s.name))
            if snake / len(funcs) > 0.9:
                hints.append("functions use snake_case")
        documented = sum(1 for s in funcs if s.docstring)
        if funcs and documented / len(funcs) > 0.5:
            hints.append("public functions are documented with docstrings")
        return hints
