from typing import Optional

from src.errors.compiler_error import CompilerError, ErrorPhase


class SemanticError(CompilerError):
    """Base exception for semantic errors."""

    def __init__(self, message: str, line: int, column: Optional[int] = None):
        super().__init__(
            phase=ErrorPhase.SEMANTIC,
            message=message,
            line=line,
            column=column,
        )

    def __str__(self):
        location = f"line {self.line}"

        if self.column is not None:
            location += f", column {self.column}"

        return (
            f"semantic error [{type(self).__name__}] "
            f"at {location}: {self.message}"
        )


class TypeMismatchError(SemanticError):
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
    def __init__(self, name: str, line: int, column: Optional[int] = None):
        self.name = name
        super().__init__(f"Undeclared symbol '{name}'", line, column)


class RedeclarationError(SemanticError):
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


class ClassNotFoundError(SemanticError):
    def __init__(self, name: str, line: int, column: Optional[int] = None):
        self.name = name
        super().__init__(f"Class '{name}' does not exist", line, column)


class CyclicInheritanceError(SemanticError):
    def __init__(self, class_name: str, line: int, column: Optional[int] = None):
        self.class_name = class_name
        super().__init__(
            f"Cyclic inheritance involving class '{class_name}'",
            line,
            column,
        )


class UnknownParentClassError(SemanticError):
    def __init__(self, name: str, line: int, column: Optional[int] = None):
        self.name = name
        super().__init__(f"Unknown parent class '{name}'", line, column)


class InvalidOverrideError(SemanticError):
    def __init__(
        self,
        method_name: str,
        line: int,
        column: Optional[int] = None,
        class_name: Optional[str] = None,
        detail: Optional[str] = None,
    ):
        self.method_name = method_name
        self.class_name = class_name

        message = f"Invalid override of method '{method_name}'"
        if class_name:
            message += f" in class '{class_name}'"
        if detail:
            message += f": {detail}"

        super().__init__(message, line, column)


class InvalidMemberAccessError(UndeclaredSymbolError):
    """Missing field or method (also an UndeclaredSymbolError for callers
    that only care that a name could not be resolved)."""

    def __init__(
        self,
        member_name: str,
        class_name: str,
        line: int,
        column: Optional[int] = None,
    ):
        self.name = member_name
        self.member_name = member_name
        self.class_name = class_name

        SemanticError.__init__(
            self,
            f"Class '{class_name}' has no accessible member '{member_name}'",
            line,
            column,
        )


class ConstructorValidationError(SemanticError):
    def __init__(
        self,
        class_name: str,
        message: str,
        line: int,
        column: Optional[int] = None,
    ):
        self.class_name = class_name

        super().__init__(
            f"Invalid constructor call for class '{class_name}': {message}",
            line,
            column,
        )