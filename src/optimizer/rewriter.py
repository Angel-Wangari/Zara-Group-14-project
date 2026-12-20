from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence

from src.ir.tac_generator import TACInstruction, TACOp

JUMP_OPS = (TACOp.GOTO, TACOp.IF_TRUE, TACOp.IF_FALSE)


class InvalidTACError(Exception):
    pass


def jump_target(instruction: TACInstruction) -> Optional[str]:
    if instruction.op in JUMP_OPS and instruction.result is not None:
        return str(instruction.result.value)
    return None


def validate_jumps(instructions: Sequence[TACInstruction]) -> None:
    """Raise InvalidTACError on duplicate labels or jumps to undefined labels."""
    labels: Dict[str, int] = {}
    for index, instruction in enumerate(instructions):
        if instruction.op == TACOp.LABEL:
            name = str(instruction.result.value)
            if name in labels:
                raise InvalidTACError(
                    f"Label {name} is defined twice (instructions {labels[name]} and {index})"
                )
            labels[name] = index
    for index, instruction in enumerate(instructions):
        target = jump_target(instruction)
        if target is not None and target not in labels:
            raise InvalidTACError(
                f"Instruction {index} ({instruction.format()}) jumps to undefined label {target}"
            )


@dataclass
class _Edit:
    replacement: Optional[List[TACInstruction]] = None
    removed: bool = False
    before: Optional[List[TACInstruction]] = None
    after: Optional[List[TACInstruction]] = None


class InstructionEditor:
    """Collects edits to a TAC list and applies them in one step.

    Every index refers to the ORIGINAL list, so one edit never shifts the
    position of another. The input list is never modified; apply() returns a
    new list and checks that every jump still has a label to go to.
    """

    def __init__(self, instructions: Sequence[TACInstruction]):
        self._original = list(instructions)
        self._edits: Dict[int, _Edit] = {}

    def _edit(self, index: int) -> _Edit:
        if not 0 <= index < len(self._original):
            raise IndexError(f"Instruction index {index} is out of range")
        return self._edits.setdefault(index, _Edit())

    def rewrite(self, index: int, instruction: TACInstruction) -> "InstructionEditor":
        edit = self._edit(index)
        if edit.removed or edit.replacement is not None:
            raise InvalidTACError(f"Instruction {index} is already being rewritten or removed")
        edit.replacement = [instruction]
        return self

    def remove(self, *indices: int) -> "InstructionEditor":
        for index in indices:
            edit = self._edit(index)
            if edit.removed or edit.replacement is not None:
                raise InvalidTACError(f"Instruction {index} is already being rewritten or removed")
            edit.removed = True
        return self

    def insert_before(self, index: int, instructions: Iterable[TACInstruction]) -> "InstructionEditor":
        self._edit(index).before = (self._edit(index).before or []) + list(instructions)
        return self

    def insert_after(self, index: int, instructions: Iterable[TACInstruction]) -> "InstructionEditor":
        self._edit(index).after = (self._edit(index).after or []) + list(instructions)
        return self

    def apply(self, validate: bool = True) -> List[TACInstruction]:
        result: List[TACInstruction] = []
        for index, instruction in enumerate(self._original):
            edit = self._edits.get(index)
            if edit is None:
                result.append(instruction)
                continue
            result.extend(edit.before or [])
            if edit.replacement is not None:
                result.extend(edit.replacement)
            elif not edit.removed:
                result.append(instruction)
            result.extend(edit.after or [])
        if validate:
            validate_jumps(result)
        return result


def rewrite_instruction(instructions: Sequence[TACInstruction], index: int,
                        new_instruction: TACInstruction) -> List[TACInstruction]:
    return InstructionEditor(instructions).rewrite(index, new_instruction).apply()


def remove_instructions(instructions: Sequence[TACInstruction],
                        indices: Iterable[int]) -> List[TACInstruction]:
    return InstructionEditor(instructions).remove(*indices).apply()


def insert_instructions(instructions: Sequence[TACInstruction], index: int,
                        new_instructions: Iterable[TACInstruction]) -> List[TACInstruction]:
    """Insert before `index`; an index equal to len(instructions) appends."""
    items = list(instructions)
    if index == len(items):
        result = items + list(new_instructions)
        validate_jumps(result)
        return result
    return InstructionEditor(items).insert_before(index, new_instructions).apply()