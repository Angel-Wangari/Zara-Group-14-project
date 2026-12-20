"""Constant folding, constant propagation, and algebraic simplification pass.

Week 8 optimization pass for Zara Group 14 (CCS 3207 Compiler Construction).
"""

from typing import Any, Dict, List, Optional, Tuple

from src.ir.tac_generator import OperandKind, TACInstruction, TACOp, TACOperand
from src.optimizer.pass_manager import OptimizationPass
from src.optimizer.rewriter import InstructionEditor

_BOUNDARY_OPS = {
    TACOp.LABEL,
    TACOp.FUNC_BEGIN,
    TACOp.FUNC_END,
    TACOp.CLASS_BEGIN,
    TACOp.CLASS_END,
    TACOp.GOTO,
    TACOp.IF_TRUE,
    TACOp.IF_FALSE,
    TACOp.CALL,
}


def _is_const(operand: Optional[TACOperand]) -> bool:
    return operand is not None and operand.kind == OperandKind.CONST


def _is_zero(operand: Optional[TACOperand]) -> bool:
    if not _is_const(operand):
        return False
    val = operand.value
    return isinstance(val, (int, float)) and not isinstance(val, bool) and val == 0


def _is_one(operand: Optional[TACOperand]) -> bool:
    if not _is_const(operand):
        return False
    val = operand.value
    return isinstance(val, (int, float)) and not isinstance(val, bool) and val == 1


def _is_number(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool)


def _same_var(a: Optional[TACOperand], b: Optional[TACOperand]) -> bool:
    return (
        a is not None
        and b is not None
        and a.kind in (OperandKind.VAR, OperandKind.TEMP)
        and a.kind == b.kind
        and a.value == b.value
    )


def _const_operand(value: Any) -> TACOperand:
    return TACOperand(OperandKind.CONST, value)


def _fold_binary(
    op: TACOp, left: TACOperand, right: TACOperand
) -> Optional[TACOperand]:
    """Fold a binary operation on two constant operands, or return None."""
    a, b = left.value, right.value

    if op == TACOp.ADD:
        if (_is_number(a) and _is_number(b)) or (isinstance(a, str) and isinstance(b, str)):
            return _const_operand(a + b)
        return None
    if op == TACOp.SUB:
        return _const_operand(a - b) if _is_number(a) and _is_number(b) else None
    if op == TACOp.MUL:
        return _const_operand(a * b) if _is_number(a) and _is_number(b) else None
    if op == TACOp.DIV:
        if not (_is_number(a) and _is_number(b)):
            return None
        if b == 0:
            # Safe division-by-zero check: leave un-folded
            return None
        if isinstance(a, int) and isinstance(b, int) and a % b == 0:
            return _const_operand(a // b)
        return _const_operand(a / b)
    if op == TACOp.MOD:
        if not (_is_number(a) and _is_number(b)) or b == 0:
            return None
        return _const_operand(a % b)

    # Relational ops
    if op == TACOp.EQ:
        return _const_operand(a == b)
    if op == TACOp.NE:
        return _const_operand(a != b)
    if op == TACOp.LT:
        return _const_operand(a < b) if _is_number(a) and _is_number(b) else None
    if op == TACOp.LE:
        return _const_operand(a <= b) if _is_number(a) and _is_number(b) else None
    if op == TACOp.GT:
        return _const_operand(a > b) if _is_number(a) and _is_number(b) else None
    if op == TACOp.GE:
        return _const_operand(a >= b) if _is_number(a) and _is_number(b) else None

    # Logical ops
    if op == TACOp.AND:
        return _const_operand(bool(a) and bool(b))
    if op == TACOp.OR:
        return _const_operand(bool(a) or bool(b))

    return None


def _fold_unary(op: TACOp, operand: TACOperand) -> Optional[TACOperand]:
    """Fold a unary operation on a constant operand, or return None."""
    val = operand.value
    if op == TACOp.NEG and _is_number(val):
        return _const_operand(-val)
    if op == TACOp.NOT and isinstance(val, bool):
        return _const_operand(not val)
    return None


def _simplify_algebraic(
    op: TACOp, left: TACOperand, right: TACOperand
) -> Optional[TACOperand]:
    """Apply safe algebraic identity simplifications."""
    if op == TACOp.ADD:
        if _is_zero(right):
            return left
        if _is_zero(left):
            return right
    elif op == TACOp.SUB:
        if _is_zero(right):
            return left
        if _same_var(left, right):
            return _const_operand(0)
    elif op == TACOp.MUL:
        if _is_zero(left) or _is_zero(right):
            return _const_operand(0)
        if _is_one(right):
            return left
        if _is_one(left):
            return right
    elif op == TACOp.DIV:
        if _is_one(right):
            return left
    elif op == TACOp.AND:
        if _is_const(left) and isinstance(left.value, bool):
            return right if left.value else _const_operand(False)
        if _is_const(right) and isinstance(right.value, bool):
            return left if right.value else _const_operand(False)
    elif op == TACOp.OR:
        if _is_const(left) and isinstance(left.value, bool):
            return _const_operand(True) if left.value else right
        if _is_const(right) and isinstance(right.value, bool):
            return _const_operand(True) if right.value else left
    return None


class ConstantFoldingPass(OptimizationPass):
    """Performs constant propagation, constant folding, and algebraic simplification.

    Iterates until a fixed point is reached (no further changes).
    """

    name = "constant_folding"

    def __init__(self, max_iterations: int = 20):
        self.max_iterations = max_iterations

    def run(self, instructions: List[TACInstruction]) -> List[TACInstruction]:
        current = list(instructions)
        for _ in range(self.max_iterations):
            updated, changed = self._run_once(current)
            current = updated
            if not changed:
                break
        return current

    def _substitute(
        self, operand: Optional[TACOperand], env: Dict[str, Any]
    ) -> Tuple[Optional[TACOperand], bool]:
        if (
            operand is not None
            and operand.kind in (OperandKind.VAR, OperandKind.TEMP)
            and operand.value in env
        ):
            return _const_operand(env[operand.value]), True
        return operand, False

    def _run_once(
        self, instructions: List[TACInstruction]
    ) -> Tuple[List[TACInstruction], bool]:
        editor = InstructionEditor(instructions)
        # Maps variable/temp name -> known constant value within the current block
        env: Dict[str, Any] = {}
        changed = False

        for index, instr in enumerate(instructions):
            # Clear known constants across control-flow / call / function boundaries
            if instr.op in _BOUNDARY_OPS:
                if instr.op in (TACOp.IF_TRUE, TACOp.IF_FALSE):
                    new_arg1, subbed = self._substitute(instr.arg1, env)
                    if subbed:
                        editor.rewrite(
                            index,
                            TACInstruction(instr.op, result=instr.result, arg1=new_arg1),
                        )
                        changed = True
                env.clear()
                continue

            arg1, sub1 = self._substitute(instr.arg1, env)
            arg2, sub2 = self._substitute(instr.arg2, env)
            new_instr: Optional[TACInstruction] = None

            if instr.op == TACOp.ASSIGN and arg1 is not None and instr.result is not None:
                if sub1:
                    new_instr = TACInstruction(instr.op, result=instr.result, arg1=arg1)
                # Update constant environment for target
                if _is_const(arg1):
                    env[str(instr.result.value)] = arg1.value
                else:
                    env.pop(str(instr.result.value), None)

            elif instr.op in (TACOp.NEG, TACOp.NOT) and arg1 is not None and instr.result is not None:
                folded = _fold_unary(instr.op, arg1) if _is_const(arg1) else None
                if folded is not None:
                    new_instr = TACInstruction(
                        TACOp.ASSIGN, result=instr.result, arg1=folded
                    )
                    env[str(instr.result.value)] = folded.value
                else:
                    if sub1:
                        new_instr = TACInstruction(
                            instr.op, result=instr.result, arg1=arg1
                        )
                    env.pop(str(instr.result.value), None)

            elif arg1 is not None and arg2 is not None and instr.result is not None:
                folded = (
                    _fold_binary(instr.op, arg1, arg2)
                    if _is_const(arg1) and _is_const(arg2)
                    else None
                )
                if folded is not None:
                    new_instr = TACInstruction(
                        TACOp.ASSIGN, result=instr.result, arg1=folded
                    )
                    env[str(instr.result.value)] = folded.value
                else:
                    simplified = _simplify_algebraic(instr.op, arg1, arg2)
                    if simplified is not None:
                        new_instr = TACInstruction(
                            TACOp.ASSIGN, result=instr.result, arg1=simplified
                        )
                        if _is_const(simplified):
                            env[str(instr.result.value)] = simplified.value
                        else:
                            env.pop(str(instr.result.value), None)
                    else:
                        if sub1 or sub2:
                            new_instr = TACInstruction(
                                instr.op, result=instr.result, arg1=arg1, arg2=arg2
                            )
                        env.pop(str(instr.result.value), None)

            elif instr.result is not None and instr.result.kind in (
                OperandKind.VAR,
                OperandKind.TEMP,
            ):
                if sub1 or sub2:
                    new_instr = TACInstruction(
                        instr.op, result=instr.result, arg1=arg1, arg2=arg2
                    )
                env.pop(str(instr.result.value), None)

            elif sub1 or sub2:
                new_instr = TACInstruction(
                    instr.op, result=instr.result, arg1=arg1, arg2=arg2
                )

            if new_instr is not None and new_instr != instr:
                editor.rewrite(index, new_instr)
                changed = True

        return editor.apply(), changed