"""Unit tests for Week 7 TAC data structures, emitters, and AST traversal."""

import unittest

from ir.tac_generator import OperandKind, TACGenerator, TACInstruction, TACOp, TACOperand
from lexer.lexer import Lexer
from parser.ast_nodes import (
    AssignStmt,
    BinaryExpr,
    Block,
    CallExpr,
    FuncDecl,
    IfStmt,
    LiteralExpr,
    Program,
    ReturnStmt,
    UnaryExpr,
    VarDecl,
    VariableExpr,
)
from parser.recursive_descent import Parser


class TestTACGenerator(unittest.TestCase):
    def setUp(self) -> None:
        self.gen = TACGenerator()

    def test_operand_and_instruction_formatting(self) -> None:
        t0 = TACOperand(OperandKind.TEMP, "t0")
        a = TACOperand(OperandKind.VAR, "a")
        c = TACOperand(OperandKind.CONST, 5)
        instr = TACInstruction(TACOp.ADD, result=t0, arg1=a, arg2=c)
        self.assertEqual(instr.format(), "t0 = a + 5")

    def test_temp_and_label_generators_and_reset(self) -> None:
        self.assertEqual(str(self.gen.new_temp()), "t0")
        self.assertEqual(str(self.gen.new_temp()), "t1")
        self.assertEqual(str(self.gen.new_label()), "L0")
        self.gen.reset()
        self.assertEqual(str(self.gen.new_temp()), "t0")
        self.assertEqual(str(self.gen.new_label()), "L0")

    def test_helper_emitters(self) -> None:
        t0 = self.gen.new_temp()
        l0 = self.gen.new_label()
        self.gen.emit_assign(t0, 10)
        self.gen.emit_if_false(t0, l0)
        self.gen.emit_label(l0)
        self.gen.emit_return(t0)

        lines = [i.format() for i in self.gen.get_instructions()]
        self.assertEqual(
            lines,
            [
                "t0 = 10",
                "ifFalse t0 goto L0",
                "L0:",
                "return t0",
            ],
        )

    def test_bottom_up_binary_and_assignment(self) -> None:
        # x = 2 + 3 * 4
        expr = BinaryExpr(
            operator="+",
            left=LiteralExpr(token=None, value=2),
            right=BinaryExpr(
                operator="*",
                left=LiteralExpr(token=None, value=3),
                right=LiteralExpr(token=None, value=4),
            ),
        )
        stmt = AssignStmt(token=None, target=VariableExpr(token=None, name="x"), value=expr)
        prog = Program(declarations=[stmt])

        instrs = self.gen.generate(prog)
        lines = [i.format() for i in instrs]
        self.assertEqual(
            lines,
            [
                "t0 = 3 * 4",
                "t1 = 2 + t0",
                "x = t1",
            ],
        )

    def test_if_else_and_function_traversal(self) -> None:
        fn = FuncDecl(
            name="check",
            return_type="int",
            params=[],
            body=Block(
                statements=[
                    VarDecl(var_type="int", name="a", initializer=LiteralExpr(token=None, value=1)),
                    IfStmt(
                        condition=UnaryExpr(
                            operator="!",
                            operand=VariableExpr(token=None, name="a"),
                        ),
                        then_block=Block(statements=[ReturnStmt(token=None, value=LiteralExpr(token=None, value=0))]),
                        else_block=Block(statements=[ReturnStmt(token=None, value=LiteralExpr(token=None, value=1))]),
                    ),
                ]
            ),
        )
        prog = Program(declarations=[fn])
        instrs = self.gen.generate(prog)
        lines = [i.format() for i in instrs]
        self.assertEqual(
            lines,
            [
                "func_begin check",
                "a = 1",
                "t0 = !a",
                "ifFalse t0 goto L0",
                "return 0",
                "goto L1",
                "L0:",
                "return 1",
                "L1:",
                "func_end check",
            ],
        )

    def test_call_expression_emits_params_then_call(self) -> None:
        call = CallExpr(
            token=None,
            callee=VariableExpr(token=None, name="add"),
            arguments=[LiteralExpr(token=None, value=1), LiteralExpr(token=None, value=2)],
        )
        prog = Program(declarations=[ReturnStmt(token=None, value=call)])
        instrs = self.gen.generate(prog)
        lines = [i.format() for i in instrs]
        self.assertEqual(
            lines,
            [
                "param 1",
                "param 2",
                "t0 = call add, 2",
                "return t0",
            ],
        )

    def test_function_parameters_and_method_declaration(self) -> None:
        source = """
        func int add(int left, int right) {
            return left - right;
        }
        class Counter {
            func int bump(int by) {
                return value - by;
            }
        }
        """
        parser = Parser(Lexer(source).tokenize())
        program = parser.parse()
        self.assertEqual(parser.errors, [])

        lines = [instruction.format() for instruction in self.gen.generate(program)]
        self.assertEqual(
            lines,
            [
                "func_begin add",
                "param_decl int left",
                "param_decl int right",
                "t0 = left - right",
                "return t0",
                "func_end add",
                "class_begin Counter",
                "func_begin Counter.bump",
                "param_decl int by",
                "t1 = value - by",
                "return t1",
                "func_end Counter.bump",
                "class_end Counter",
            ],
        )


if __name__ == "__main__":
    unittest.main()
