from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional

# 1. DATA TYPES AND SYMBOL KINDS

class DataType(Enum):
    INTEGER = "integer"
    FLOAT = "float"
    STRING = "string"
    ARRAY = "array"
    STACK = "stack"


class Kind(Enum):
    VARIABLE = "variable"
    PARAMETER = "parameter"
    FUNCTION = "function"
    METHOD = "method"
    CLASS = "class"


# Words that cannot be used as symbol names. Keep this in sync with the
# keyword table of the Week 2 lexer.
RESERVED_WORDS = frozenset({
    "if", "else", "do", "while", "for",
    "function", "method", "return", "class",
    "integer", "float", "string", "array", "stack",
})


# 2. SYMBOL OBJECT

@dataclass
class Symbol:
    name: str
    kind: Kind
    data_type: Optional[DataType] = None
    value: Any = None

    # Used by Array and Stack
    element_type: Optional[DataType] = None
    size: Optional[int] = None

    # Additional compiler information
    scope: str = "global"
    line: Optional[int] = None
    params: list = field(default_factory=list)
    parent_class: Optional[str] = None
    type_name: Optional[str] = None

    def type_label(self) -> str:
        """Readable type: 'integer', 'array<integer>[5]', 'stack<string>', '-'."""

        if self.data_type is None:
            type_name = self.type_name or "-"
            if type_name == "array" and self.size is not None:
                return f"array[{self.size}]"
            return type_name

        data_type = (
            self.data_type.value if self.data_type else "-"
        )

        if self.data_type in (DataType.ARRAY, DataType.STACK):
            if self.element_type:
                data_type += f"<{self.element_type.value}>"

        if self.data_type == DataType.ARRAY and self.size is not None:
            data_type += f"[{self.size}]"

        return data_type

    def __str__(self):
        data_type = self.type_label()

        return (
            f"{self.name:<12} "
            f"{self.kind.value:<12} "
            f"{data_type:<18} "
            f"value={self.value!r:<14} "
            f"scope={self.scope} "
            f"line={self.line}"
        )
