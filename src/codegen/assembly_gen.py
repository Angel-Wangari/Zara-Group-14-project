"""Compatibility exports for the assembly code generator."""

from src.codegen.machine_code import (
    AssemblyInstruction,
    CodeGenerator,
    LabelGenerator,
    RegisterAllocator,
    RegisterPool,
)

__all__ = [
    "AssemblyInstruction",
    "CodeGenerator",
    "LabelGenerator",
    "RegisterAllocator",
    "RegisterPool",
]
