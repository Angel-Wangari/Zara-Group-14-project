"""Compatibility exports for the assembly code generator."""

from src.codegen.machine_code import (
    AssemblyInstruction,
    CodeGenerator,
    LabelGenerator,
    RegisterAllocator,
    RegisterPool,
)
from src.codegen.tac_codegen import TACCodeGenerator

__all__ = [
    "AssemblyInstruction",
    "CodeGenerator",
    "LabelGenerator",
    "RegisterAllocator",
    "RegisterPool",
    "TACCodeGenerator",
]
