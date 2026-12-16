from dataclasses import dataclass
from enum import Enum
from typing import Optional

from src.semantic.errors import SemanticError


class ErrorPhase(Enum):
    LEXICAL = "lexical"
    SYNTAX = "syntax"
    SEMANTIC = "semantic"


@dataclass(frozen=True)
class CompilerDiagnostic:
    phase: ErrorPhase
    message: str
    line: int
    column: Optional[int] = None
    error_type: Optional[str] = None

    def __str__(self) -> str:
        location = f"line {self.line}"
        if self.column is not None:
            location += f", column {self.column}"
        error = f"{self.phase.value} error"
        if self.error_type is not None:
            error += f" [{self.error_type}]"
        return f"{error} at {location}: {self.message}"


class ErrorReporter:
    """Collect and format lexical, syntax, and semantic diagnostics."""

    def __init__(self):
        self.diagnostics: list[CompilerDiagnostic] = []

    def report(
        self,
        phase: ErrorPhase,
        message: str,
        line: int,
        column: Optional[int] = None,
        error_type: Optional[str] = None,
    ) -> CompilerDiagnostic:
        diagnostic = CompilerDiagnostic(phase, message, line, column, error_type)
        self.diagnostics.append(diagnostic)
        return diagnostic

    def lexical(self, message: str, line: int, column: Optional[int] = None):
        return self.report(ErrorPhase.LEXICAL, message, line, column)

    def syntax(self, message: str, line: int, column: Optional[int] = None):
        return self.report(ErrorPhase.SYNTAX, message, line, column)

    def semantic(self, message: str, line: int, column: Optional[int] = None):
        return self.report(ErrorPhase.SEMANTIC, message, line, column)

    def semantic_error(self, error: SemanticError) -> CompilerDiagnostic:
        if not isinstance(error, SemanticError):
            raise TypeError("semantic_error() expects a SemanticError")
        return self.report(
            ErrorPhase.SEMANTIC,
            error.message,
            error.line,
            error.column,
            type(error).__name__,
        )

    def has_errors(self) -> bool:
        return bool(self.diagnostics)

    @property
    def error_count(self) -> int:
        return len(self.diagnostics)

    def clear(self) -> None:
        self.diagnostics.clear()

    def get_diagnostics(self) -> list[CompilerDiagnostic]:
        return list(self.diagnostics)

    def format_all(self) -> str:
        return "\n".join(str(diagnostic) for diagnostic in self.diagnostics)

    def print_all(self) -> None:
        if not self.diagnostics:
            print("No errors found.")
            return
        print(self.format_all())
