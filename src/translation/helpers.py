"""Utilities for generating and formatting three-address code."""

from typing import Iterable, List, Optional


class TempGenerator:
    """Generates unique temporary names (t1, t2, ...)."""

    def __init__(self, prefix: str = "t") -> None:
        self.prefix = prefix
        self._counter = 0

    def new_temp(self) -> str:
        self._counter += 1
        return f"{self.prefix}{self._counter}"

    def reset(self) -> None:
        self._counter = 0


class LabelGenerator:
    """Generates unique control-flow labels (L1, L2, ...)."""

    def __init__(self, prefix: str = "L") -> None:
        self.prefix = prefix
        self._counter = 0

    def new_label(self) -> str:
        self._counter += 1
        return f"{self.prefix}{self._counter}"

    def reset(self) -> None:
        self._counter = 0


class InstructionEmitter:
    """Collects and formats generated instructions."""

    def __init__(self) -> None:
        self.instructions: List[str] = []

    def emit(self, instruction: str) -> None:
        self.instructions.append(instruction)

    def extend(self, instructions: Iterable[str]) -> None:
        self.instructions.extend(instructions)

    def label(self, name: str) -> None:
        self.emit(f"{name}:")

    def clear(self) -> None:
        self.instructions.clear()

    def get_code(self) -> List[str]:
        return list(self.instructions)

    def format(self, indent: str = "") -> str:
        return "\n".join(f"{indent}{line}" for line in self.instructions)

    def __str__(self) -> str:
        return self.format()


def format_instructions(instructions: Iterable[str], indent: str = "") -> str:
    """Format an iterable of instructions as newline-separated text."""
    return "\n".join(f"{indent}{line}" for line in instructions)
