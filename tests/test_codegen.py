import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from codegen.assembly_gen import MIPSAssemblyGenerator, sanitize_label
from ir.tac_generator import OperandKind, TACInstruction, TACOp, TACOperand


def _var(name: str) -> TACOperand:
    return TACOperand(OperandKind.VAR, name)


def _temp(name: str) -> TACOperand:
    return TACOperand(OperandKind.TEMP, name)


def _const(val) -> TACOperand:
    return TACOperand(OperandKind.CONST, val)


def _func(name: str) -> TACOperand:
    return TACOperand(OperandKind.FUNC, name)


def _label(name: str) -> TACOperand:
    return TACOperand(OperandKind.LABEL, name)


class TestMIPSAssemblyGenerator(unittest.TestCase):
    def setUp(self) -> None:
        self.gen = MIPSAssemblyGenerator()

    def test_function_prologue_epilogue_and_callee_saved(self) -> None:
        tac = [
            TACInstruction(TACOp.FUNC_BEGIN, arg1=_func("add_two")),
            TACInstruction(TACOp.PARAM_DECL, result=_var("a")),
            TACInstruction(TACOp.PARAM_DECL, result=_var("b")),
            TACInstruction(TACOp.ADD, result=_temp("t0"), arg1=_var("a"), arg2=_var("b")),
            TACInstruction(TACOp.RETURN, arg1=_temp("t0")),
            TACInstruction(TACOp.FUNC_END, arg1=_func("add_two")),
        ]
        asm = self.gen.generate(tac)

        self.assertIn("add_two:", asm)
        self.assertIn("sw $ra, 4($sp)", asm)
        self.assertIn("sw $fp, 0($sp)", asm)
        self.assertIn("move $fp, $sp", asm)
        # Callee-saved registers saved & restored
        self.assertIn("sw $s0, -4($fp)", asm)
        self.assertIn("lw $s0, -4($fp)", asm)
        # Return value in $v0 and epilogue jump
        self.assertIn("lw $v0,", asm)
        self.assertIn("j add_two__epilogue", asm)
        self.assertIn("jr $ra", asm)

    def test_param_and_call_register_and_stack_args(self) -> None:
        # 6 arguments: first 4 in $a0-$a3, args 5 and 6 on stack
        tac = [
            TACInstruction(TACOp.FUNC_BEGIN, arg1=_func("caller")),
            TACInstruction(TACOp.PARAM, arg1=_const(1)),
            TACInstruction(TACOp.PARAM, arg1=_const(2)),
            TACInstruction(TACOp.PARAM, arg1=_const(3)),
            TACInstruction(TACOp.PARAM, arg1=_const(4)),
            TACInstruction(TACOp.PARAM, arg1=_const(5)),
            TACInstruction(TACOp.PARAM, arg1=_const(6)),
            TACInstruction(TACOp.CALL, result=_temp("t0"), arg1=_func("sum6"), arg2=_const(6)),
            TACInstruction(TACOp.RETURN, arg1=_temp("t0")),
            TACInstruction(TACOp.FUNC_END, arg1=_func("caller")),
            TACInstruction(TACOp.FUNC_BEGIN, arg1=_func("sum6")),
            TACInstruction(TACOp.PARAM_DECL, result=_var("p0")),
            TACInstruction(TACOp.PARAM_DECL, result=_var("p1")),
            TACInstruction(TACOp.PARAM_DECL, result=_var("p2")),
            TACInstruction(TACOp.PARAM_DECL, result=_var("p3")),
            TACInstruction(TACOp.PARAM_DECL, result=_var("p4")),
            TACInstruction(TACOp.PARAM_DECL, result=_var("p5")),
            TACInstruction(TACOp.RETURN, arg1=_var("p4")),
            TACInstruction(TACOp.FUNC_END, arg1=_func("sum6")),
        ]
        asm = self.gen.generate(tac)

        # Register args $a0-$a3
        self.assertIn("li $a0, 1", asm)
        self.assertIn("li $a1, 2", asm)
        self.assertIn("li $a2, 3", asm)
        self.assertIn("li $a3, 4", asm)
        # Stack args (2 extra * 4 = 8 bytes)
        self.assertIn("addi $sp, $sp, -8", asm)
        self.assertIn("sw $t0, 0($sp)", asm)
        self.assertIn("sw $t0, 4($sp)", asm)
        self.assertIn("jal sum6", asm)
        self.assertIn("addi $sp, $sp, 8", asm)
        # Callee reads 5th and 6th args from 8($fp) and 12($fp)
        self.assertIn("lw $t0, 8($fp)", asm)
        self.assertIn("lw $t0, 12($fp)", asm)

    def test_week9_method_and_constructor_calls(self) -> None:
        tac = [
            TACInstruction(TACOp.CLASS_BEGIN, arg1=_func("Point")),
            TACInstruction(TACOp.FUNC_BEGIN, arg1=_func("Point.Point")),
            TACInstruction(TACOp.PARAM_DECL, result=_var("self")),
            TACInstruction(TACOp.PARAM_DECL, result=_var("x")),
            TACInstruction(TACOp.STORE_MEMBER, result=_var("self"), arg1=_const("x"), arg2=_var("x")),
            TACInstruction(TACOp.FUNC_END, arg1=_func("Point.Point")),
            TACInstruction(TACOp.FUNC_BEGIN, arg1=_func("Point.getX")),
            TACInstruction(TACOp.PARAM_DECL, result=_var("self")),
            TACInstruction(TACOp.LOAD_MEMBER, result=_temp("t0"), arg1=_var("self"), arg2=_const("x")),
            TACInstruction(TACOp.RETURN, arg1=_temp("t0")),
            TACInstruction(TACOp.FUNC_END, arg1=_func("Point.getX")),
            TACInstruction(TACOp.CLASS_END, arg1=_func("Point")),
            TACInstruction(TACOp.FUNC_BEGIN, arg1=_func("main")),
            TACInstruction(TACOp.NEW, result=_var("p"), arg1=_func("Point"), arg2=_const(2)),
            TACInstruction(TACOp.PARAM, arg1=_var("p")),
            TACInstruction(TACOp.PARAM, arg1=_const(10)),
            TACInstruction(TACOp.CALL, result=None, arg1=_func("Point.Point"), arg2=_const(2)),
            TACInstruction(TACOp.PARAM, arg1=_var("p")),
            TACInstruction(TACOp.CALL, result=_temp("t1"), arg1=_func("Point.getX"), arg2=_const(1)),
            TACInstruction(TACOp.RETURN, arg1=_temp("t1")),
            TACInstruction(TACOp.FUNC_END, arg1=_func("main")),
        ]
        asm = self.gen.generate(tac)

        self.assertEqual(sanitize_label("Point.getX"), "Point__getX")
        self.assertIn("Point__Point:", asm)
        self.assertIn("Point__getX:", asm)
        self.assertIn("jal Point__Point", asm)
        self.assertIn("jal Point__getX", asm)
        # Receiver `p` passed in $a0
        self.assertIn("lw $a0,", asm)

    def test_recursive_and_nested_calls_preserve_registers(self) -> None:
        tac = [
            TACInstruction(TACOp.FUNC_BEGIN, arg1=_func("fact")),
            TACInstruction(TACOp.PARAM_DECL, result=_var("n")),
            TACInstruction(TACOp.LE, result=_temp("t0"), arg1=_var("n"), arg2=_const(1)),
            TACInstruction(TACOp.IF_FALSE, arg1=_temp("t0"), arg2=_label("L1")),
            TACInstruction(TACOp.RETURN, arg1=_const(1)),
            TACInstruction(TACOp.LABEL, arg1=_label("L1")),
            TACInstruction(TACOp.SUB, result=_temp("t1"), arg1=_var("n"), arg2=_const(1)),
            TACInstruction(TACOp.PARAM, arg1=_temp("t1")),
            TACInstruction(TACOp.CALL, result=_temp("t2"), arg1=_func("fact"), arg2=_const(1)),
            TACInstruction(TACOp.MUL, result=_temp("t3"), arg1=_var("n"), arg2=_temp("t2")),
            TACInstruction(TACOp.RETURN, arg1=_temp("t3")),
            TACInstruction(TACOp.FUNC_END, arg1=_func("fact")),
        ]
        asm = self.gen.generate(tac)

        # Caller-saved $t0-$t3 saved/restored around recursive `jal fact`
        self.assertIn("addi $sp, $sp, -16", asm)
        self.assertIn("jal fact", asm)
        self.assertIn("addi $sp, $sp, 16", asm)
        # Callee-saved $s0-$s3 and $ra/$fp saved/restored
        self.assertIn("sw $ra, 4($sp)", asm)
        self.assertIn("lw $ra, 4($sp)", asm)
        self.assertIn("sw $s3, -16($fp)", asm)
        self.assertIn("lw $s3, -16($fp)", asm)


if __name__ == "__main__":
    unittest.main()
