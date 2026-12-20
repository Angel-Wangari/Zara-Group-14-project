import unittest

from src.ir.tac_generator import OperandKind, TACInstruction, TACOp, TACOperand
from src.optimizer.dead_code import (
    DeadCodeEliminationPass,
    find_dead_assignment_indices,
    find_dead_assignments,
    is_side_effect_instruction,
)
from src.optimizer.pass_manager import PassManager


def var(name):
    return TACOperand(OperandKind.VAR, name)


def temp(name):
    return TACOperand(OperandKind.TEMP, name)


def const(value):
    return TACOperand(OperandKind.CONST, value)


def label(name):
    return TACOperand(OperandKind.LABEL, name)


class TestDeadCodeElimination(unittest.TestCase):
    def test_removes_unused_temporary_assignment(self):
        code = [
            TACInstruction(TACOp.SUB, result=temp("t3"), arg1=var("a"), arg2=var("b")),
        ]
        result = DeadCodeEliminationPass().run(code)
        self.assertEqual(result, [])

    def test_removes_overwritten_assignment(self):
        code = [
            TACInstruction(TACOp.ASSIGN, result=var("x"), arg1=const(1)),
            TACInstruction(TACOp.ASSIGN, result=var("x"), arg1=const(2)),
            TACInstruction(TACOp.RETURN, arg1=var("x")),
        ]
        result = DeadCodeEliminationPass().run(code)
        self.assertEqual(result, code[1:])

    def test_keeps_result_used_on_a_later_block(self):
        code = [
            TACInstruction(TACOp.ASSIGN, result=var("x"), arg1=const(1)),
            TACInstruction(TACOp.IF_FALSE, result=label("exit"), arg1=var("c")),
            TACInstruction(TACOp.RETURN, arg1=var("x")),
            TACInstruction(TACOp.LABEL, result=label("exit")),
            TACInstruction(TACOp.RETURN, arg1=var("x")),
        ]
        result = DeadCodeEliminationPass().run(code)
        self.assertEqual(result, code)

    def test_cascades_through_unused_temporary_chain(self):
        code = [
            TACInstruction(TACOp.ADD, result=temp("t0"), arg1=const(1), arg2=const(2)),
            TACInstruction(TACOp.MUL, result=temp("t1"), arg1=temp("t0"), arg2=const(3)),
            TACInstruction(TACOp.SUB, result=temp("t2"), arg1=temp("t1"), arg2=const(4)),
        ]
        pass_ = DeadCodeEliminationPass()
        result = pass_.run(code)
        self.assertEqual(result, [])
        self.assertEqual(pass_.dead_assignment_indices, [0, 1, 2])
        self.assertEqual(pass_.removal_rounds, 3)

    def test_preserves_side_effecting_instructions(self):
        code = [
            TACInstruction(TACOp.CALL, result=temp("result"), arg1=var("f"), arg2=const(0)),
            TACInstruction(TACOp.NEW, result=temp("obj"), arg1=var("Object")),
            TACInstruction(TACOp.STORE_INDEX, result=var("a"), arg1=const(0), arg2=const(7)),
            TACInstruction(TACOp.STORE_MEMBER, result=var("obj"), arg1=var("field"), arg2=const(7)),
            TACInstruction(TACOp.ARRAY_ALLOC, result=temp("array"), arg1=const(10)),
            TACInstruction(TACOp.PARAM, arg1=var("arg")),
            TACInstruction(TACOp.RETURN),
        ]
        result = DeadCodeEliminationPass().run(code)
        self.assertEqual(result, code)

    def test_identifies_side_effect_ops(self):
        side_effects = [
            TACInstruction(TACOp.CALL, arg1=var("f"), arg2=const(0)),
            TACInstruction(TACOp.RETURN),
            TACInstruction(TACOp.PARAM, arg1=var("arg")),
            TACInstruction(TACOp.GOTO, result=label("exit")),
            TACInstruction(TACOp.LABEL, result=label("exit")),
            TACInstruction(TACOp.STORE_INDEX, result=var("a"), arg1=const(0), arg2=const(7)),
            TACInstruction(TACOp.NEW, result=temp("obj"), arg1=var("Object")),
        ]
        self.assertTrue(all(is_side_effect_instruction(i) for i in side_effects))

    def test_preserves_live_variable_assignment(self):
        code = [
            TACInstruction(TACOp.ASSIGN, result=var("globalValue"), arg1=const(3)),
            TACInstruction(TACOp.RETURN, arg1=var("globalValue")),
        ]
        result = DeadCodeEliminationPass().run(code)
        self.assertEqual(result, code)

    def test_finder_reports_dead_instructions(self):
        code = [
            TACInstruction(TACOp.ASSIGN, result=var("a"), arg1=const(1)),
            TACInstruction(TACOp.RETURN),
        ]
        self.assertEqual(find_dead_assignment_indices(code), [0])
        self.assertEqual(find_dead_assignments(code), [code[0]])

    def test_integrates_with_pass_manager(self):
        code = [
            TACInstruction(TACOp.ADD, result=temp("t0"), arg1=const(1), arg2=const(2)),
        ]
        result = PassManager([DeadCodeEliminationPass()]).run(code)
        self.assertEqual(result.instructions, [])


if __name__ == "__main__":
    unittest.main()
