from dataclasses import dataclass, field, replace
from typing import Iterable, List, Optional, Sequence

from src.ir.tac_generator import TACInstruction
from src.optimizer.rewriter import InvalidTACError, validate_jumps

DEFAULT_PASS_ORDER = [
    "constant_folding",
    "dead_code_elimination",
    "loop_invariant_code_motion",
]


class OptimizerError(Exception):
    pass


class OptimizationPass:
    """Base class for every optimization pass.

    A pass takes a list of TAC instructions and returns a new list. It must
    not rely on modifying the list it is given, and it should make its edits
    with InstructionEditor (src/optimizer/rewriter.py).
    """

    name = "unnamed_pass"

    def run(self, instructions: List[TACInstruction]) -> List[TACInstruction]:
        raise NotImplementedError


@dataclass
class PassRecord:
    iteration: int
    name: str
    before: int
    after: int
    changed: bool


@dataclass
class OptimizationResult:
    instructions: List[TACInstruction]
    records: List[PassRecord] = field(default_factory=list)
    iterations: int = 0

    def summary(self) -> str:
        lines = []
        for record in self.records:
            mark = "changed" if record.changed else "no change"
            lines.append(
                f"round {record.iteration}  {record.name:<28} "
                f"{record.before:>4} -> {record.after:<4} {mark}"
            )
        return "\n".join(lines)


class PassManager:
    """Runs passes in order, repeating the whole pipeline until nothing changes.

    The input is copied first and every pass's output is checked for broken
    jumps, so a faulty pass is reported by name instead of corrupting later passes.
    """

    def __init__(self, passes: Optional[Iterable[OptimizationPass]] = None,
                 max_iterations: int = 10):
        self.passes: List[OptimizationPass] = list(passes or [])
        self.max_iterations = max_iterations

    def add_pass(self, optimization_pass: OptimizationPass) -> "PassManager":
        self.passes.append(optimization_pass)
        return self

    @classmethod
    def with_default_order(cls, passes: Iterable[OptimizationPass],
                           max_iterations: int = 10) -> "PassManager":
        def position(optimization_pass: OptimizationPass) -> int:
            name = optimization_pass.name
            return DEFAULT_PASS_ORDER.index(name) if name in DEFAULT_PASS_ORDER else len(DEFAULT_PASS_ORDER)

        return cls(sorted(passes, key=position), max_iterations)

    def run(self, instructions: Sequence[TACInstruction]) -> OptimizationResult:
        current = [replace(instruction) for instruction in instructions]
        result = OptimizationResult(instructions=current)
        for iteration in range(1, self.max_iterations + 1):
            changed_this_round = False
            for optimization_pass in self.passes:
                before = current
                try:
                    current = list(optimization_pass.run([replace(i) for i in before]))
                    validate_jumps(current)
                except InvalidTACError as error:
                    raise OptimizerError(
                        f"Pass '{optimization_pass.name}' produced invalid TAC: {error}"
                    ) from error
                changed = current != before
                changed_this_round = changed_this_round or changed
                result.records.append(
                    PassRecord(iteration, optimization_pass.name, len(before), len(current), changed)
                )
            result.iterations = iteration
            if not changed_this_round:
                break
        result.instructions = current
        return result