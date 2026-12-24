from dataclasses import dataclass
from typing import Optional

from src.errors.compiler_error import (
    CompilerError,
    ErrorPhase,
    ErrorSeverity,
)


@dataclass(frozen=True)
class CompilerDiagnostic:
    phase: ErrorPhase
    message: str
    line: int
    column: Optional[int] = None
    severity: ErrorSeverity = ErrorSeverity.ERROR
    error_type: Optional[str] = None

    def __str__(self):
        location = f"line {self.line}"

        if self.column is not None:
            location += f", column {self.column}"

        error = f"{self.phase.value} {self.severity.value}"

        if self.error_type:
            error += f" [{self.error_type}]"

        return f"{error} at {location}: {self.message}"


class ErrorReporter:
    """Collects and formats errors from all compiler phases."""

    def __init__(self):
        self.diagnostics: list[CompilerDiagnostic] = []

    def report(
        self,
        phase: ErrorPhase,
        message: str,
        line: int,
        column: Optional[int] = None,
        severity: ErrorSeverity = ErrorSeverity.ERROR,
        error_type: Optional[str] = None,
    ) -> CompilerDiagnostic:

        diagnostic = CompilerDiagnostic(
            phase=phase,
            message=message,
            line=line,
            column=column,
            severity=severity,
            error_type=error_type,
        )

        self.diagnostics.append(diagnostic)
        return diagnostic

    def lexical(self, message, line, column=None):
        return self.report(ErrorPhase.LEXICAL, message, line, column)

    def syntax(self, message, line, column=None):
        return self.report(ErrorPhase.SYNTAX, message, line, column)

    def semantic(self, message, line, column=None):
        return self.report(ErrorPhase.SEMANTIC, message, line, column)

    def add_error(self, error: CompilerError):
        if not isinstance(error, CompilerError):
            raise TypeError("add_error() expects a CompilerError")

        return self.report(
            phase=error.phase,
            message=error.message,
            line=error.line,
            column=error.column,
            severity=error.severity,
            error_type=type(error).__name__,
        )

    def semantic_error(self, error):
        from src.semantic.errors import SemanticError

        if not isinstance(error, SemanticError):
            raise TypeError("semantic_error() expects a SemanticError")

        return self.add_error(error)

    def has_errors(self):
        return any(
            diagnostic.severity == ErrorSeverity.ERROR
            for diagnostic in self.diagnostics
        )

    @property
    def error_count(self):
        return sum(
            diagnostic.severity == ErrorSeverity.ERROR
            for diagnostic in self.diagnostics
        )

    def clear(self):
        self.diagnostics.clear()

    def get_diagnostics(self):
        return list(self.diagnostics)

    def format_all(self):
        return "\n".join(str(item) for item in self.diagnostics)

    def print_all(self):
        if not self.diagnostics:
            print("No errors found.")
            return

        print(self.format_all())