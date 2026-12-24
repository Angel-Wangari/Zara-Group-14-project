from enum import Enum


class ErrorPhase(Enum):
    LEXICAL = "lexical"
    SYNTAX = "syntax"
    SEMANTIC = "semantic"


class ErrorSeverity(Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class CompilerError(Exception):
    """Base class for all Zara compiler errors."""

    def __init__(
        self,
        phase: ErrorPhase,
        message: str,
        line: int,
        column: int | None = None,
        severity: ErrorSeverity = ErrorSeverity.ERROR,
    ):
        self.phase = phase
        self.message = message
        self.line = line
        self.column = column
        self.severity = severity

        super().__init__(message)

    def __str__(self):
        location = f"line {self.line}"

        if self.column is not None:
            location += f", column {self.column}"

        return (
            f"{self.phase.value} {self.severity.value} "
            f"at {location}: {self.message}"
        )