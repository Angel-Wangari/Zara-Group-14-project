"""Dead-code elimination based on liveness and use/definition data."""

from typing import List, Sequence, Set

from src.ir.tac_generator import OperandKind, TACInstruction, TACOp
from src.optimizer.liveness import build_liveness, instruction_definitions
from src.optimizer.pass_manager import OptimizationPass
from src.optimizer.rewriter import InstructionEditor


PURE_ASSIGNMENT_OPS = {
    TACOp.ASSIGN,
    TACOp.ADD,
    TACOp.SUB,
    TACOp.MUL,
    TACOp.DIV,
    TACOp.MOD,
    TACOp.EQ,
    TACOp.NE,
    TACOp.LT,
    TACOp.LE,
    TACOp.GT,
    TACOp.GE,
    TACOp.AND,
    TACOp.OR,
    TACOp.NOT,
    TACOp.NEG,
    TACOp.LOAD_INDEX,
    TACOp.LOAD_MEMBER,
}


SIDE_EFFECT_OPS = {
    TACOp.LABEL,
    TACOp.GOTO,
    TACOp.IF_TRUE,
    TACOp.IF_FALSE,
    TACOp.CALL,
    TACOp.PARAM,
    TACOp.PARAM_DECL,
    TACOp.RETURN,
    TACOp.FUNC_BEGIN,
    TACOp.FUNC_END,
    TACOp.CLASS_BEGIN,
    TACOp.CLASS_END,
    TACOp.ARRAY_ALLOC,
    TACOp.STORE_INDEX,
    TACOp.STORE_MEMBER,
    TACOp.NEW,
}


def is_side_effect_instruction(instruction: TACInstruction) -> bool:
    """Return whether an instruction can affect control, memory, calls, or I/O."""
    return instruction.op in SIDE_EFFECT_OPS


def preserves_global_assignment(instructions: Sequence[TACInstruction],
                                index: int,
                                instruction: TACInstruction) -> bool:
    """No symbol-table scope metadata is available in raw TAC; liveness decides."""
    return False


def _is_dead_assignment(instruction: TACInstruction,
                        live_out: Set[str],
                        preserve_global: bool = False) -> bool:
    if is_side_effect_instruction(instruction):
        return False
    if instruction.op not in PURE_ASSIGNMENT_OPS:
        return False
    definitions = instruction_definitions(instruction)
    if not definitions:
        return False
    if preserve_global:
        return False
    return all(name not in live_out for name in definitions)


def find_dead_assignment_indices(instructions: Sequence[TACInstruction]) -> List[int]:
    """Return indices of assignments whose result is not live after the instruction."""
    liveness = build_liveness(instructions)
    return [
        index
        for index in range(len(instructions))
        if _is_dead_assignment(
            instructions[index],
            liveness.result.instruction_live_out[index],
            preserves_global_assignment(
                instructions, index, instructions[index]
            ),
        )
    ]


def find_dead_assignments(instructions: Sequence[TACInstruction]) -> List[TACInstruction]:
    """Return the dead assignment instruction objects."""
    indices = set(find_dead_assignment_indices(instructions))
    return [instruction for index, instruction in enumerate(instructions)
            if index in indices]


class DeadCodeEliminationPass(OptimizationPass):
    """Remove assignments with results that are never read or live at program exit."""

    name = "dead_code_elimination"

    def __init__(self, max_iterations: int = 20):
        self.max_iterations = max_iterations
        self.dead_assignment_indices: List[int] = []
        self.dead_assignments: List[TACInstruction] = []
        self.removal_rounds = 0
        self.iterations = 0

    def run(self, instructions: List[TACInstruction]) -> List[TACInstruction]:
        current = list(instructions)
        index_map = list(range(len(current)))
        all_dead_indices: Set[int] = set()
        all_dead_assignments: List[TACInstruction] = []
        removal_rounds = 0

        for _ in range(self.max_iterations):
            indices = find_dead_assignment_indices(current)
            if not indices:
                break
            removal_rounds += 1

            removed = set(indices)
            all_dead_indices.update(index_map[index] for index in indices)
            all_dead_assignments.extend(current[index] for index in indices
                                        if current[index] not in all_dead_assignments)

            editor = InstructionEditor(current)
            editor.remove(*indices)
            current = editor.apply()
            index_map = [original for current_index, original in enumerate(index_map)
                         if current_index not in removed]

        self.dead_assignment_indices = sorted(all_dead_indices)
        self.dead_assignments = all_dead_assignments
        self.removal_rounds = removal_rounds
        self.iterations = removal_rounds
        return current

    def find_dead_assignment_indices(
        self, instructions: Sequence[TACInstruction]
    ) -> List[int]:
        return find_dead_assignment_indices(instructions)

    def find_dead_assignments(
        self, instructions: Sequence[TACInstruction]
    ) -> List[TACInstruction]:
        return find_dead_assignments(instructions)


DeadCodeElimination = DeadCodeEliminationPass
DeadCodePass = DeadCodeEliminationPass
