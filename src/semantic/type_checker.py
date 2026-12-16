from dataclasses import fields
from typing import Any

from parser.ast_nodes import Node


class SemanticAnalyzer:
    """Base visitor for traversing the parser's abstract syntax tree."""

    def analyze(self, node: Node) -> None:
        """Visit an AST root, typically a Program returned by a parser."""
        self.visit(node)

    def visit(self, node: Node) -> Any:
        """Dispatch to a node-specific visitor, falling back to generic traversal."""
        if not isinstance(node, Node):
            raise TypeError("visit() expects an AST Node")

        visitor = getattr(self, f"visit_{type(node).__name__}", self.generic_visit)
        return visitor(node)

    def generic_visit(self, node: Node) -> None:
        """Visit AST children in node fields while leaving tokens and values untouched."""
        for field in fields(node):
            self._visit_child(getattr(node, field.name))

    def _visit_child(self, value: Any) -> None:
        if isinstance(value, Node):
            self.visit(value)
        elif isinstance(value, (list, tuple)):
            for item in value:
                self._visit_child(item)
