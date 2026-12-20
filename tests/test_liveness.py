import unittest

from src.ir.tac_generator import OperandKind, TACInstruction, TACOp, TACOperand
from src.optimizer.cfg import build_cfg
from src.optimizer.liveness import (
    analyze_liveness,
    analyze_use_def,
    build_liveness,
    build_use_def_chains,
)


def var(name):
    return TACOperand(OperandKind.VAR, name)


def temp(name):
    return TACOperand(OperandKind.TEMP, name)


def const(value):
    return TACOperand(OperandKind.CONST, value)


def assign(dest, source):
    return TACInstruction(TACOp.ASSIGN, result=var(dest), arg1=source)


class TestLiveness(unittest.TestCase):
    def test_straight_line_instruction_liveness(self):
        code = [
            assign("a", const(1)),
            assign("b", var("a")),
            TACInstruction(TACOp.ADD, result=var("c"), arg1=var("a"), arg2=var("b")),
            TACInstruction(TACOp.RETURN, arg1=var("c")),
        ]

        analysis = build_liveness(code)
        self.assertEqual(analysis.live_in[0], set())
        self.assertEqual(analysis.live_out[0], set())
        self.assertEqual(analysis.instruction_live_in[3], {"c"})
        self.assertEqual(analysis.instruction_live_in[2], {"a", "b"})
        self.assertEqual(analysis.instruction_live_in[1], {"a"})

    def test_loop_live_in_uses_back_edge(self):
        code = [
            TACInstruction(TACOp.ASSIGN, result=var("i"), arg1=const(0)),
            TACInstruction(TACOp.LABEL, result=TACOperand(OperandKind.LABEL, "top")),
            TACInstruction(TACOp.ASSIGN, result=temp("t0"), arg1=var("i")),
            TACInstruction(TACOp.ADD, result=var("i"), arg1=var("i"), arg2=const(1)),
            TACInstruction(TACOp.IF_FALSE, result=TACOperand(OperandKind.LABEL, "exit"), arg1=var("i")),
            TACInstruction(TACOp.GOTO, result=TACOperand(OperandKind.LABEL, "top")),
            TACInstruction(TACOp.LABEL, result=TACOperand(OperandKind.LABEL, "exit")),
        ]
        result = analyze_liveness(code)
        top = build_cfg(code).block_for_label("top")
        self.assertIn("i", result.live_in[top.id])

    def test_accepts_cfg_and_reports_uses_and_defs(self):
        code = [assign("a", const(1)), TACInstruction(TACOp.RETURN, arg1=var("a"))]
        cfg = build_cfg(code)
        result = analyze_liveness(cfg)
        self.assertEqual(result.block_use[0], set())
        self.assertEqual(result.block_def[0], {"a"})


class TestUseDefChains(unittest.TestCase):
    def test_straight_line_use_def_and_def_use(self):
        code = [
            assign("a", const(1)),
            assign("b", var("a")),
            TACInstruction(TACOp.ADD, result=var("c"), arg1=var("a"), arg2=var("b")),
            TACInstruction(TACOp.RETURN, arg1=var("c")),
        ]

        chains = build_use_def_chains(code)
        self.assertEqual(chains.definitions["a"], [0])
        self.assertEqual(chains.uses["a"], [1, 2])
        self.assertEqual(chains.use_def[1], [0])
        self.assertEqual(chains.use_def[2], [0, 1])
        self.assertEqual(chains.use_def[3], [2])
        self.assertEqual(chains.def_use[0], [1, 2])

    def test_branch_join_keeps_reaching_definitions(self):
        code = [
            TACInstruction(TACOp.IF_FALSE, result=TACOperand(OperandKind.LABEL, "else"), arg1=var("c")),
            assign("x", const(1)),
            TACInstruction(TACOp.GOTO, result=TACOperand(OperandKind.LABEL, "join")),
            TACInstruction(TACOp.LABEL, result=TACOperand(OperandKind.LABEL, "else")),
            assign("x", const(2)),
            TACInstruction(TACOp.LABEL, result=TACOperand(OperandKind.LABEL, "join")),
            TACInstruction(TACOp.RETURN, arg1=var("x")),
        ]
        chains = analyze_use_def(code)
        self.assertEqual(chains.use_def[6], [1, 4])

    def test_accepts_cfg(self):
        code = [assign("a", const(1)), TACInstruction(TACOp.RETURN, arg1=var("a"))]
        chains = build_use_def_chains(build_cfg(code))
        self.assertEqual(chains.use_def[1], [0])


if __name__ == "__main__":
    unittest.main()
