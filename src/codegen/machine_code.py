"""Base utilities for emitting target assembly machine code.

This module contains the shared emitter, label generator, and register pool
used by the Zara code-generation passes.
"""

from dataclasses import dataclass
from typing import Dict, Iterable, Iterator, List, Optional, Sequence, Union


@dataclass(frozen=True)
class AssemblyInstruction:
    """A single target-ISA assembly instruction."""

    mnemonic: str
    operands: tuple[object, ...] = ()
    comment: Optional[str] = None

    def format(self, indent: str = "    ") -> str:
        """Format the instruction without a label or section prefix."""
        line = self.mnemonic
        if self.operands:
            line += " " + ", ".join(str(operand) for operand in self.operands)
        if self.comment:
            line += f"  # {self.comment}"
        return f"{indent}{line}"

    def __str__(self) -> str:
        return self.format(indent="")


class LabelGenerator:
    """Generates unique target labels."""

    def __init__(self, prefix: str = "L", start: int = 1) -> None:
        self.prefix = prefix
        self.start = start
        self._counter = start - 1

    def new_label(self) -> str:
        """Return a fresh label name without the trailing colon."""
        self._counter += 1
        return f"{self.prefix}{self._counter}"

    def reset(self) -> None:
        self._counter = self.start - 1

    def __iter__(self) -> Iterator[str]:
        while True:
            yield self.new_label()


class RegisterPool:
    """Pool of the ten caller-save target registers."""

    def __init__(self, registers: Optional[Sequence[str]] = None) -> None:
        if registers is None:
            self.registers = [f"$t{i}" for i in range(10)]
        else:
            self.registers = list(registers)
        self.reset()

    @property
    def available(self) -> List[str]:
        return [register for register in self.registers if register in self._free]

    @property
    def available_registers(self) -> List[str]:
        return list(self.available)

    def allocate(self) -> str:
        if not self._free:
            raise RuntimeError("No target registers are available")
        register = self._free.pop(0)
        self._allocated.add(register)
        return register

    def free(self, register: str) -> None:
        if register not in self.registers:
            raise ValueError(f"Unknown target register: {register}")
        if register not in self._allocated:
            return
        self._allocated.remove(register)
        self._free.append(register)

    def release(self, register: str) -> None:
        self.free(register)

    allocate_register = allocate
    free_register = free
    release_register = release

    def is_free(self, register: str) -> bool:
        return register in self._free

    def reset(self) -> None:
        self._free = list(self.registers)
        self._allocated = set()


class RegisterAllocator:
    """Allocate registers and associate them with TAC or source values."""

    def __init__(self, registers: Optional[Sequence[str]] = None) -> None:
        self.pool = RegisterPool(registers)
        self.bindings: Dict[object, str] = {}

    @property
    def available_registers(self) -> List[str]:
        return self.pool.available_registers

    def allocate(self, value: Optional[object] = None) -> str:
        """Allocate a register, optionally binding it to a value."""
        if value is not None:
            existing = self.bindings.get(value)
            if existing is not None:
                return existing
        register = self.pool.allocate()
        if value is not None:
            self.bindings[value] = register
        return register

    allocate_register = allocate

    def get_register(self, value: object) -> Optional[str]:
        return self.bindings.get(value)

    def bind(self, value: object, register: str) -> str:
        if register not in self.pool.registers:
            raise ValueError(f"Unknown target register: {register}")
        if register not in self.pool.available_registers:
            if self.get_register(value) != register:
                raise RuntimeError(f"Register {register} is already allocated")
        else:
            self.pool._free.remove(register)
            self.pool._allocated.add(register)
        self.bindings[value] = register
        return register

    def free(self, register: str) -> None:
        self.pool.free(register)
        for value, allocated in list(self.bindings.items()):
            if allocated == register:
                del self.bindings[value]

    free_register = free
    release_register = free

    def reset(self) -> None:
        self.pool.reset()
        self.bindings.clear()


class CodeGenerator:
    """Base machine-code emitter for the Zara target ISA."""

    def __init__(
        self,
        label_generator: Optional[LabelGenerator] = None,
        register_allocator: Optional[RegisterAllocator] = None,
    ) -> None:
        self.label_generator = label_generator or LabelGenerator()
        self.labels = self.label_generator
        self.register_allocator = register_allocator or RegisterAllocator()
        self.registers = self.register_allocator
        self.assembly_instructions: List[Union[AssemblyInstruction, str]] = []
        self.instructions = self.assembly_instructions
        self._label_counter = 0
        self._named_label_generators: Dict[str, LabelGenerator] = {}

    def reset(self) -> None:
        """Clear emitted output and reset helper generators."""
        self.assembly_instructions.clear()
        self.label_generator.reset()
        self.register_allocator.reset()
        self._label_counter = 0
        self._named_label_generators.clear()

    def new_label(self, prefix: Optional[str] = None) -> str:
        if prefix is None:
            return self.label_generator.new_label()
        if prefix not in self._named_label_generators:
            self._named_label_generators[prefix] = LabelGenerator(prefix=prefix)
        return self._named_label_generators[prefix].new_label()

    def emit(
        self,
        mnemonic: str,
        *operands: object,
        comment: Optional[str] = None,
    ) -> AssemblyInstruction:
        """Create and append a target assembly instruction."""
        instruction = AssemblyInstruction(
            mnemonic=str(mnemonic),
            operands=tuple(operands),
            comment=comment,
        )
        self.assembly_instructions.append(instruction)
        return instruction

    emit_instruction = emit

    def emit_line(self, line: str) -> str:
        """Append a raw assembly line; primarily for directives and framing."""
        self.assembly_instructions.append(line)
        return line

    def emit_label(self, label: Union[str, object]) -> str:
        label_name = str(label)
        if not label_name.endswith(":"):
            label_name = f"{label_name}:"
        self.assembly_instructions.append(label_name)
        return label_name

    def emit_directive(self, directive: str, *operands: object) -> str:
        line = str(directive)
        if operands:
            line += " " + ", ".join(str(operand) for operand in operands)
        return self.emit_line(line)

    def allocate_register(self, value: Optional[object] = None) -> str:
        return self.register_allocator.allocate(value)

    def get_register(self, value: object) -> Optional[str]:
        return self.register_allocator.get_register(value)

    def free_register(self, register: str) -> None:
        self.register_allocator.free(register)

    def release_register(self, register: str) -> None:
        self.register_allocator.free(register)

    def get_instructions(self) -> List[Union[AssemblyInstruction, str]]:
        return list(self.assembly_instructions)

    def get_code(self) -> List[str]:
        """Return formatted assembly lines."""
        result: List[str] = []
        for item in self.assembly_instructions:
            if isinstance(item, AssemblyInstruction):
                result.append(item.format())
            else:
                result.append(str(item))
        return result

    def format(self, indent: str = "    ") -> str:
        result: List[str] = []
        for item in self.assembly_instructions:
            if isinstance(item, AssemblyInstruction):
                result.append(item.format(indent=indent))
            elif str(item).endswith(":"):
                result.append(str(item))
            else:
                result.append(str(item))
        return "\n".join(result)

    def __str__(self) -> str:
        return self.format()


def format_machine_code(instructions: Iterable[Union[AssemblyInstruction, str]]) -> str:
    """Format an iterable of emitted assembly items."""
    lines: List[str] = []
    for item in instructions:
        if isinstance(item, AssemblyInstruction):
            lines.append(item.format())
        else:
            lines.append(str(item))
    return "\n".join(lines)
