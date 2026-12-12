from dataclasses import dataclass
from enum import Enum
from typing import Optional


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

    def __str__(self) -> str:
        location = f"line {self.line}"
        if self.column is not None:
            location += f", column {self.column}"
        return f"{self.phase.value} error at {location}: {self.message}"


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
    ) -> CompilerDiagnostic:
        diagnostic = CompilerDiagnostic(phase, message, line, column)
        self.diagnostics.append(diagnostic)
        return diagnostic

    def lexical(self, message: str, line: int, column: Optional[int] = None):
        return self.report(ErrorPhase.LEXICAL, message, line, column)

    def syntax(self, message: str, line: int, column: Optional[int] = None):
        return self.report(ErrorPhase.SYNTAX, message, line, column)

    def semantic(self, message: str, line: int, column: Optional[int] = None):
        return self.report(ErrorPhase.SEMANTIC, message, line, column)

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
