"""Synthesised attributes used by the Zara syntax-directed translator.

Each AST visit returns one SynthesizedAttributes instance.  Child code is
combined in source order, while expression results are represented by `place`.
"""

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class SynthesizedAttributes:
    """Information computed for an AST node from its children.

    Attributes:
        place: Name/address containing an expression result, when applicable.
        code: Three-address instructions generated for this node.
        type_name: Optional source-language type information.
        true_label: Destination used when the expression is true.
        false_label: Destination used when the expression is false.
        next_label: Optional label marking the continuation after this node.
    """

    place: Optional[str] = None
    code: List[str] = field(default_factory=list)
    type_name: Optional[str] = None
    true_label: Optional[str] = None
    false_label: Optional[str] = None
    next_label: Optional[str] = None

    def extend(self, other: "SynthesizedAttributes") -> None:
        """Append another node's instructions, preserving execution order."""
        self.code.extend(other.code)

    def emit(self, instruction: str) -> None:
        """Append one instruction to this node's generated code."""
        self.code.append(instruction)
