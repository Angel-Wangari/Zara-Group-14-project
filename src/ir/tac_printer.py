"""Human-readable terminal printer for TAC instruction sequences."""

from typing import Iterable

from src.ir.tac_generator import TACInstruction


def format_tac(instructions: Iterable[TACInstruction]) -> str:
    """Return numbered TAC instructions as a single printable string."""
    lines = [instruction.format() for instruction in instructions]
    if not lines:
        return "(no TAC instructions generated)"
    width = len(str(len(lines)))
    return "\n".join(f"{index:>{width}}: {line}" for index, line in enumerate(lines, 1))


def print_tac(instructions: Iterable[TACInstruction]) -> None:
    """Print a TAC instruction sequence to the terminal."""
    print(format_tac(instructions))
