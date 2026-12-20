import unittest

from src.ir.tac_generator import OperandKind, TACInstruction, TACOp, TACOperand
from src.optimizer.constant_folding import ConstantFoldingPass
from src.optimizer.pass_manager import PassManager


def const(v):
    return TACOperand(OperandKind.CONST, v)


def var(name):
    return TACOperand(OperandKind.VAR, name)


def temp(name):
    return TACOperand(OperandKind.TEMP, name)


def lbl(name):
    return TACOperand(OperandKind.LABEL, name)


class TestConstantFoldingPass(unittest.TestCase):
    def setUp(self):
        self.opt = ConstantFoldingPass()

    def test_folds_binary_arithmetic_and_relational(self):
        code = [
            TACInstruction(TACOp.ADD, result=temp("t0"), arg1=const(3), arg2=const(4)),
            TACInstruction(TACOp.MUL, result=temp("t1"), arg1=const(2), arg2=const(5)),
            TACInstruction(TACOp.DIV, result=temp("t2"), arg1=const(10), arg2=const(2)),
            TACInstruction(TACOp.MOD, result=temp("t3"), arg1=const(10), arg2=const(3)),
            TACInstruction(TACOp.GT, result=temp("t4"), arg1=const(5), arg2=const(2)),
        ]
        result = self.opt.run(code)
        self.assertEqual([i.format() for i in result], [
            "t0 = 7",
            "t1 = 10",
            "t2 = 5",
            "t3 = 1",
            "t4 = true",
        ])

    def test_folds_unary_operations(self):
        code = [
            TACInstruction(TACOp.NEG, result=temp("t0"), arg1=const(7)),
            TACInstruction(TACOp.NOT, result=temp("t1"), arg1=const(True)),
        ]
        result = self.opt.run(code)
        self.assertEqual([i.format() for i in result], [
            "t0 = -7",
            "t1 = false",
        ])

    def test_propagates_and_folds_to_fixed_point(self):
        code = [
            TACInstruction(TACOp.ASSIGN, result=var("a"), arg1=const(2)),
            TACInstruction(TACOp.ASSIGN, result=var("b"), arg1=const(3)),
            TACInstruction(TACOp.ADD, result=temp("t0"), arg1=var("a"), arg2=var("b")),
            TACInstruction(TACOp.MUL, result=temp("t1"), arg1=temp("t0"), arg2=const(4)),
            TACInstruction(TACOp.ASSIGN, result=var("c"), arg1=temp("t1")),
        ]
        result = self.opt.run(code)
        self.assertEqual([i.format() for i in result], [
            "a = 2",
            "b = 3",
            "t0 = 5",
            "t1 = 20",
            "c = 20",
        ])

    def test_invalidates_constant_on_reassignment_and_labels(self):
        code = [
            TACInstruction(TACOp.ASSIGN, result=var("x"), arg1=const(10)),
            TACInstruction(TACOp.LABEL, result=lbl("L0")),
            TACInstruction(TACOp.ADD, result=temp("t0"), arg1=var("x"), arg2=const(1)),
        ]
        result = self.opt.run(code)
        # x must NOT be propagated across label L0
        self.assertEqual(result[2].op, TACOp.ADD)
        self.assertEqual(result[2].arg1, var("x"))

    def test_division_and_modulo_by_zero_are_safe(self):
        code = [
            TACInstruction(TACOp.DIV, result=temp("t0"), arg1=const(10), arg2=const(0)),
            TACInstruction(TACOp.MOD, result=temp("t1"), arg1=const(10), arg2=const(0)),
        ]
        result = self.opt.run(code)
        self.assertEqual(result, code)

    def test_algebraic_identities(self):
        code = [
            TACInstruction(TACOp.ADD, result=temp("t0"), arg1=var("x"), arg2=const(0)),
            TACInstruction(TACOp.ADD, result=temp("t1"), arg1=const(0), arg2=var("x")),
            TACInstruction(TACOp.SUB, result=temp("t2"), arg1=var("x"), arg2=const(0)),
            TACInstruction(TACOp.SUB, result=temp("t3"), arg1=var("x"), arg2=var("x")),
            TACInstruction(TACOp.MUL, result=temp("t4"), arg1=var("x"), arg2=const(1)),
            TACInstruction(TACOp.MUL, result=temp("t5"), arg1=const(1), arg2=var("x")),
            TACInstruction(TACOp.MUL, result=temp("t6"), arg1=var("x"), arg2=const(0)),
            TACInstruction(TACOp.DIV, result=temp("t7"), arg1=var("x"), arg2=const(1)),
        ]
        result = self.opt.run(code)
        self.assertEqual([i.format() for i in result], [
            "t0 = x",
            "t1 = x",
            "t2 = x",
            "t3 = 0",
            "t4 = x",
            "t5 = x",
            "t6 = 0",
            "t7 = x",
        ])

    def test_integrates_with_pass_manager(self):
        code = [
            TACInstruction(TACOp.ADD, result=temp("t0"), arg1=const(1), arg2=const(2)),
            TACInstruction(TACOp.MUL, result=temp("t1"), arg1=temp("t0"), arg2=const(10)),
        ]
        pm = PassManager.with_default_order([ConstantFoldingPass()])
        res = pm.run(code)
        self.assertEqual([i.format() for i in res.instructions], [
            "t0 = 3",
            "t1 = 30",
        ])


if __name__ == "__main__":
    unittest.main()