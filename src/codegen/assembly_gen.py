"""Compatibility exports for the assembly code generator."""

from src.codegen.calling_convention import CallingConventionMixin, sanitize_label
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
    "CallingConventionMixin",
    "CodeGenerator",
    "LabelGenerator",
    "RegisterAllocator",
    "RegisterPool",
    "TACCodeGenerator",
    "sanitize_label",
]
