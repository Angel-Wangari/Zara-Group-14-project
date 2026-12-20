from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Set

from src.ir.tac_generator import TACInstruction, TACOp
from src.optimizer.rewriter import jump_target

BLOCK_ENDERS = (TACOp.GOTO, TACOp.IF_TRUE, TACOp.IF_FALSE, TACOp.RETURN, TACOp.FUNC_END)


@dataclass
class BasicBlock:
    id: int
    start: int
    instructions: List[TACInstruction]
    label: Optional[str] = None
    successors: List[int] = field(default_factory=list)
    predecessors: List[int] = field(default_factory=list)

    @property
    def end(self) -> int:
        return self.start + len(self.instructions)

    @property
    def last(self) -> TACInstruction:
        return self.instructions[-1]


class ControlFlowGraph:
    """Basic blocks and control-flow edges for a TAC program.

    A block starts at the first instruction, at every label, at every FUNC_BEGIN
    and after every jump, return or FUNC_END. Control never falls into a
    function from the code above it, so each function has its own entry block,
    and a return flows to the block holding that function's FUNC_END.
    """

    def __init__(self, instructions: Sequence[TACInstruction]):
        self.blocks: List[BasicBlock] = []
        self.entries: List[int] = []
        self._label_block: Dict[str, int] = {}
        self._build(list(instructions))

    def _build(self, instructions: List[TACInstruction]) -> None:
        leaders: Set[int] = {0} if instructions else set()
        for index, instruction in enumerate(instructions):
            if instruction.op in (TACOp.LABEL, TACOp.FUNC_BEGIN):
                leaders.add(index)
            if instruction.op in BLOCK_ENDERS and index + 1 < len(instructions):
                leaders.add(index + 1)

        starts = sorted(leaders)
        for block_id, start in enumerate(starts):
            end = starts[block_id + 1] if block_id + 1 < len(starts) else len(instructions)
            block = BasicBlock(block_id, start, instructions[start:end])
            if block.instructions[0].op == TACOp.LABEL:
                block.label = str(block.instructions[0].result.value)
                self._label_block[block.label] = block_id
            self.blocks.append(block)

        for block in self.blocks:
            if block.instructions[0].op == TACOp.FUNC_BEGIN or block.id == 0:
                self.entries.append(block.id)

        for block in self.blocks:
            last = block.last
            following = self.blocks[block.id + 1] if block.id + 1 < len(self.blocks) else None
            can_fall_through = (
                following is not None
                and following.instructions[0].op != TACOp.FUNC_BEGIN
                and last.op not in (TACOp.GOTO, TACOp.RETURN, TACOp.FUNC_END)
            )
            target = jump_target(last)
            if target is not None and target in self._label_block:
                self._link(block.id, self._label_block[target])
            if can_fall_through:
                self._link(block.id, following.id)
            if last.op == TACOp.RETURN:
                exit_block = self._function_exit(block.id)
                if exit_block is not None:
                    self._link(block.id, exit_block)

    def _function_exit(self, block_id: int) -> Optional[int]:
        for other in self.blocks[block_id + 1:]:
            if other.instructions[0].op == TACOp.FUNC_BEGIN:
                return None
            if other.last.op == TACOp.FUNC_END:
                return other.id
        return None

    def _link(self, source: int, destination: int) -> None:
        if destination not in self.blocks[source].successors:
            self.blocks[source].successors.append(destination)
            self.blocks[destination].predecessors.append(source)

    def successors_of(self, block: BasicBlock) -> List[BasicBlock]:
        return [self.blocks[i] for i in block.successors]

    def predecessors_of(self, block: BasicBlock) -> List[BasicBlock]:
        return [self.blocks[i] for i in block.predecessors]

    def block_for_label(self, label: str) -> Optional[BasicBlock]:
        index = self._label_block.get(label)
        return self.blocks[index] if index is not None else None

    def block_containing(self, instruction_index: int) -> Optional[BasicBlock]:
        for block in self.blocks:
            if block.start <= instruction_index < block.end:
                return block
        return None

    def reachable_blocks(self) -> List[BasicBlock]:
        seen: Set[int] = set()
        stack = list(self.entries)
        while stack:
            block_id = stack.pop()
            if block_id in seen:
                continue
            seen.add(block_id)
            stack.extend(self.blocks[block_id].successors)
        return [block for block in self.blocks if block.id in seen]

    def unreachable_blocks(self) -> List[BasicBlock]:
        reachable = {block.id for block in self.reachable_blocks()}
        return [block for block in self.blocks if block.id not in reachable]

    def to_instructions(self) -> List[TACInstruction]:
        return [instruction for block in self.blocks for instruction in block.instructions]

    def format(self) -> str:
        lines = []
        for block in self.blocks:
            targets = ", ".join(f"B{i}" for i in block.successors) or "-"
            name = f" ({block.label})" if block.label else ""
            lines.append(f"B{block.id}{name} [{block.start}:{block.end}] -> {targets}")
            lines.extend(f"    {instruction.format()}" for instruction in block.instructions)
        return "\n".join(lines)


def build_cfg(instructions: Sequence[TACInstruction]) -> ControlFlowGraph:
    return ControlFlowGraph(instructions)