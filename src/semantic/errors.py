from typing import Optional


class SemanticError(Exception):
    """Base exception for semantic errors with source location information."""

    def __init__(self, message: str, line: int, column: Optional[int] = None):
        self.message = message
        self.line = line
        self.column = column
        super().__init__(message)

    def __str__(self) -> str:
        location = f"line {self.line}"
        if self.column is not None:
            location += f", column {self.column}"
        return f"semantic error [{type(self).__name__}] at {location}: {self.message}"


class TypeMismatchError(SemanticError):
    """Raised when an expression or value has an incompatible type."""

    def __init__(
        self,
        expected_type: str,
        actual_type: str,
        line: int,
        column: Optional[int] = None,
        context: Optional[str] = None,
    ):
        self.expected_type = expected_type
        self.actual_type = actual_type
        self.context = context
        prefix = f"Type mismatch in {context}" if context else "Type mismatch"
        message = f"{prefix}: expected {expected_type}, got {actual_type}"
        super().__init__(message, line, column)


class UndeclaredSymbolError(SemanticError):
    """Raised when a symbol is referenced before it is declared."""

    def __init__(self, name: str, line: int, column: Optional[int] = None):
        self.name = name
        super().__init__(f"Undeclared symbol '{name}'", line, column)


class RedeclarationError(SemanticError):
    """Raised when a symbol is declared more than once in the same scope."""

    def __init__(
        self,
        name: str,
        line: int,
        column: Optional[int] = None,
        previous_line: Optional[int] = None,
    ):
        self.name = name
        self.previous_line = previous_line
        message = f"Redeclaration of symbol '{name}'"
        if previous_line is not None:
            message += f" (previously declared at line {previous_line})"
        super().__init__(message, line, column)


class FunctionValidationError(SemanticError):
    """Raised when a function declaration, call, or return is invalid."""
