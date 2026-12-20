"""Liveness analysis and use/definition chains for TAC control-flow graphs."""

from dataclasses import dataclass
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

from src.ir.tac_generator import OperandKind, TACInstruction, TACOp
from src.optimizer.cfg import BasicBlock, ControlFlowGraph, build_cfg


Variable = str


def operand_name(operand) -> Optional[Variable]:
    """Return the variable name for a variable/temp operand."""
    if operand is not None and operand.kind in (OperandKind.VAR, OperandKind.TEMP):
        return str(operand.value)
    return None


def instruction_definitions(instruction: TACInstruction) -> Set[Variable]:
    op = instruction.op
    result = operand_name(instruction.result)

    if op in (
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
        TACOp.ARRAY_ALLOC,
        TACOp.LOAD_INDEX,
        TACOp.LOAD_MEMBER,
        TACOp.CALL,
        TACOp.NEW,
        TACOp.PARAM_DECL,
    ):
        return {result} if result is not None else set()
    return set()


def instruction_uses(instruction: TACInstruction) -> Set[Variable]:
    op = instruction.op
    uses: Set[Variable] = set()

    if op in (TACOp.IF_TRUE, TACOp.IF_FALSE, TACOp.RETURN, TACOp.PARAM):
        name = operand_name(instruction.arg1)
        if name is not None:
            uses.add(name)
    elif op in (TACOp.ASSIGN,):
        name = operand_name(instruction.arg1)
        if name is not None:
            uses.add(name)
    elif op in (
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
        TACOp.ARRAY_ALLOC,
        TACOp.LOAD_INDEX,
        TACOp.LOAD_MEMBER,
    ):
        for operand in (instruction.arg1, instruction.arg2):
            name = operand_name(operand)
            if name is not None:
                uses.add(name)
    elif op == TACOp.STORE_INDEX:
        for operand in (instruction.result, instruction.arg1, instruction.arg2):
            name = operand_name(operand)
            if name is not None:
                uses.add(name)
    elif op == TACOp.STORE_MEMBER:
        for operand in (instruction.result, instruction.arg1, instruction.arg2):
            name = operand_name(operand)
            if name is not None:
                uses.add(name)

    # The value of a regular assignment destination is not read.  Similarly,
    # function names and label/count operands are not variable uses.
    return uses


@dataclass
class LivenessResult:
    cfg: ControlFlowGraph
    live_in: Dict[int, Set[Variable]]
    live_out: Dict[int, Set[Variable]]
    instruction_live_in: Dict[int, Set[Variable]]
    instruction_live_out: Dict[int, Set[Variable]]
    block_def: Dict[int, Set[Variable]]
    block_use: Dict[int, Set[Variable]]

    def get_live_in(self, block: object) -> Set[Variable]:
        block_id = block.id if isinstance(block, BasicBlock) else int(block)
        return set(self.live_in[block_id])

    def get_live_out(self, block: object) -> Set[Variable]:
        block_id = block.id if isinstance(block, BasicBlock) else int(block)
        return set(self.live_out[block_id])

    def format(self) -> str:
        lines = []
        for block in self.cfg.blocks:
            incoming = ", ".join(sorted(self.live_in[block.id])) or "-"
            outgoing = ", ".join(sorted(self.live_out[block.id])) or "-"
            lines.append(f"B{block.id}: live-in {{{incoming}}}, live-out {{{outgoing}}}")
        return "\n".join(lines)


class LivenessAnalysis:
    def __init__(self, instructions: Optional[Sequence[TACInstruction]] = None,
                 cfg: Optional[ControlFlowGraph] = None):
        if cfg is None:
            if instructions is None:
                raise ValueError("provide instructions or a CFG")
            cfg = build_cfg(instructions)
        self.cfg = cfg
        self.instructions = cfg.to_instructions()
        self.result = self._analyze()

    def _analyze(self) -> LivenessResult:
        block_def: Dict[int, Set[Variable]] = {}
        block_use: Dict[int, Set[Variable]] = {}

        for block in self.cfg.blocks:
            defs: Set[Variable] = set()
            uses: Set[Variable] = set()
            for instruction in block.instructions:
                for name in instruction_uses(instruction):
                    if name not in defs:
                        uses.add(name)
                defs.update(instruction_definitions(instruction))
            block_def[block.id] = defs
            block_use[block.id] = uses

        live_in = {block.id: set() for block in self.cfg.blocks}
        live_out = {block.id: set() for block in self.cfg.blocks}

        changed = True
        while changed:
            changed = False
            for block in reversed(self.cfg.blocks):
                outgoing = set()
                for successor_id in block.successors:
                    outgoing.update(live_in[successor_id])
                incoming = block_use[block.id] | (outgoing - block_def[block.id])
                if incoming != live_in[block.id] or outgoing != live_out[block.id]:
                    live_in[block.id] = incoming
                    live_out[block.id] = outgoing
                    changed = True

        instruction_live_in: Dict[int, Set[Variable]] = {}
        instruction_live_out: Dict[int, Set[Variable]] = {}
        for block in self.cfg.blocks:
            live = set(live_out[block.id])
            for offset in range(len(block.instructions) - 1, -1, -1):
                index = block.start + offset
                instruction = block.instructions[offset]
                instruction_live_out[index] = set(live)
                live = instruction_uses(instruction) | (live - instruction_definitions(instruction))
                instruction_live_in[index] = set(live)

        return LivenessResult(
            cfg=self.cfg,
            live_in=live_in,
            live_out=live_out,
            instruction_live_in=instruction_live_in,
            instruction_live_out=instruction_live_out,
            block_def=block_def,
            block_use=block_use,
        )

    # Public convenience attributes
    @property
    def live_in(self) -> Dict[int, Set[Variable]]:
        return self.result.live_in

    @property
    def live_out(self) -> Dict[int, Set[Variable]]:
        return self.result.live_out

    @property
    def live_in_blocks(self) -> Dict[int, Set[Variable]]:
        return self.result.live_in

    @property
    def live_out_blocks(self) -> Dict[int, Set[Variable]]:
        return self.result.live_out

    @property
    def instruction_live_in(self) -> Dict[int, Set[Variable]]:
        return self.result.instruction_live_in

    @property
    def instruction_live_out(self) -> Dict[int, Set[Variable]]:
        return self.result.instruction_live_out

    @property
    def block_def(self) -> Dict[int, Set[Variable]]:
        return self.result.block_def

    @property
    def block_use(self) -> Dict[int, Set[Variable]]:
        return self.result.block_use

    def get_live_in(self, block: object) -> Set[Variable]:
        return self.result.get_live_in(block)

    def get_live_out(self, block: object) -> Set[Variable]:
        return self.result.get_live_out(block)

    def format(self) -> str:
        return self.result.format()


@dataclass
class UseDefChains:
    cfg: ControlFlowGraph
    instructions: List[TACInstruction]
    definitions: Dict[Variable, List[int]]
    uses: Dict[Variable, List[int]]
    use_def: Dict[int, List[int]]
    def_use: Dict[int, List[int]]
    instruction_uses: Dict[int, Set[Variable]]
    instruction_definitions: Dict[int, Set[Variable]]
    block_in: Dict[int, Set[int]]
    block_out: Dict[int, Set[int]]

    @classmethod
    def analyze(cls, instructions: Sequence[TACInstruction]) -> "UseDefChains":
        cfg = build_cfg(instructions)
        return cls.build(cfg)

    @classmethod
    def build(cls, cfg: ControlFlowGraph) -> "UseDefChains":
        instructions = cfg.to_instructions()
        definitions: Dict[Variable, List[int]] = {}
        uses: Dict[Variable, List[int]] = {}
        instruction_uses_by_index: Dict[int, Set[Variable]] = {}
        instruction_definitions_by_index: Dict[int, Set[Variable]] = {}

        for index, instruction in enumerate(instructions):
            defined = instruction_definitions(instruction)
            used = instruction_uses(instruction)
            instruction_definitions_by_index[index] = defined
            instruction_uses_by_index[index] = used
            for name in defined:
                definitions.setdefault(name, []).append(index)
            for name in used:
                uses.setdefault(name, []).append(index)

        defs_by_variable: Dict[Variable, Set[int]] = {
            name: set(indices) for name, indices in definitions.items()
        }
        block_in = {block.id: set() for block in cfg.blocks}
        block_out = {block.id: set() for block in cfg.blocks}

        changed = True
        while changed:
            changed = False
            for block in cfg.blocks:
                reaching = set()
                for predecessor_id in block.predecessors:
                    reaching.update(block_out[predecessor_id])

                outgoing = set(reaching)
                for offset, instruction in enumerate(block.instructions):
                    index = block.start + offset
                    for name in instruction_definitions_by_index[index]:
                        outgoing.difference_update(defs_by_variable[name])
                        outgoing.add(index)

                if reaching != block_in[block.id] or outgoing != block_out[block.id]:
                    block_in[block.id] = reaching
                    block_out[block.id] = outgoing
                    changed = True

        use_def: Dict[int, List[int]] = {index: [] for index in range(len(instructions))}
        def_use: Dict[int, List[int]] = {index: [] for index in range(len(instructions))}

        for block in cfg.blocks:
            reaching = set(block_in[block.id])
            for offset, instruction in enumerate(block.instructions):
                index = block.start + offset
                used = instruction_uses_by_index[index]
                for name in used:
                    matching = sorted(
                        definition
                        for definition in reaching
                        if name in instruction_definitions_by_index[definition]
                    )
                    use_def[index].extend(matching)
                for name in instruction_definitions_by_index[index]:
                    reaching.difference_update(defs_by_variable[name])
                    reaching.add(index)

        for use_index, def_indices in use_def.items():
            use_def[use_index] = sorted(set(def_indices))
            for def_index in use_def[use_index]:
                def_use[def_index].append(use_index)
        for def_index in def_use:
            def_use[def_index] = sorted(set(def_use[def_index]))

        return cls(
            cfg=cfg,
            instructions=instructions,
            definitions=definitions,
            uses=uses,
            use_def=use_def,
            def_use=def_use,
            instruction_uses=instruction_uses_by_index,
            instruction_definitions=instruction_definitions_by_index,
            block_in=block_in,
            block_out=block_out,
        )

    @property
    def defs(self) -> Dict[Variable, List[int]]:
        return self.definitions

    @property
    def defs_by_name(self) -> Dict[Variable, List[int]]:
        return self.definitions

    @property
    def uses_by_name(self) -> Dict[Variable, List[int]]:
        return self.uses

    @property
    def use_to_defs(self) -> Dict[int, List[int]]:
        return self.use_def

    @property
    def def_to_uses(self) -> Dict[int, List[int]]:
        return self.def_use

    @property
    def use_def_chains(self) -> Dict[int, List[int]]:
        return self.use_def

    @property
    def def_use_chains(self) -> Dict[int, List[int]]:
        return self.def_use


def analyze_liveness(instructions: Sequence[TACInstruction]) -> LivenessResult:
    if isinstance(instructions, ControlFlowGraph):
        return LivenessAnalysis(cfg=instructions).result
    return LivenessAnalysis(instructions).result


def build_liveness(instructions: Sequence[TACInstruction]) -> LivenessAnalysis:
    if isinstance(instructions, ControlFlowGraph):
        return LivenessAnalysis(cfg=instructions)
    return LivenessAnalysis(instructions)


def build_use_def_chains(instructions: Sequence[TACInstruction]) -> UseDefChains:
    if isinstance(instructions, ControlFlowGraph):
        return UseDefChains.build(instructions)
    return UseDefChains.analyze(instructions)


def analyze_use_def(instructions: Sequence[TACInstruction]) -> UseDefChains:
    if isinstance(instructions, ControlFlowGraph):
        return UseDefChains.build(instructions)
    return UseDefChains.analyze(instructions)
