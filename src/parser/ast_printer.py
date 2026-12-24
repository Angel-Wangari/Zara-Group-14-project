from dataclasses import fields, is_dataclass
from typing import Any

from src.lexer.tokens import Token
from src.parser.ast_nodes import Node


def format_ast(node: Any, indent: int = 0) -> str:
    """Return a clean, indented string representation of an AST node."""
    pad = "  " * indent

    if node is None:
        return f"{pad}None"

    if isinstance(node, Token):
        return f"{pad}{node.type.name}({node.lexeme!r})"

    if isinstance(node, list):
        if not node:
            return f"{pad}[]"
        lines = []
        for item in node:
            lines.append(format_ast(item, indent))
        return "\n".join(lines)

    if is_dataclass(node) and isinstance(node, Node):
        lines = [f"{pad}{node.__class__.__name__}"]
        child_pad = "  " * (indent + 1)
        for f in fields(node):
            value = getattr(node, f.name)
            if value is None:
                continue
            if isinstance(value, list):
                if not value:
                    lines.append(f"{child_pad}{f.name}: []")
                else:
                    lines.append(f"{child_pad}{f.name}:")
                    lines.append(format_ast(value, indent + 2))
            elif is_dataclass(value) and isinstance(value, Node):
                lines.append(f"{child_pad}{f.name}:")
                lines.append(format_ast(value, indent + 2))
            elif isinstance(value, Token):
                lines.append(f"{child_pad}{f.name}: {value.type.name}({value.lexeme!r})")
            else:
                lines.append(f"{child_pad}{f.name}: {value!r}")
        return "\n".join(lines)

    return f"{pad}{node!r}"


def print_ast(node: Any, indent: int = 0) -> None:
    """Print an AST node in a clean, indented format."""
    print(format_ast(node, indent))
