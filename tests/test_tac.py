
"""Unit and integration tests for Week 7 TAC generation."""

import unittest
from pathlib import Path

from src.ir.tac_generator import (
    OperandKind, TACGenerator, TACInstruction, TACOp, TACOperand
)
from src.ir.tac_printer import format_tac
from src.ir.zara_tac_generator import ZaraTACGenerator
from src.lexer.lexer import Lexer
from src.parser.ast_nodes import (
    AssignStmt, BinaryExpr, Block, CallExpr, FuncDecl, IfStmt,
    LiteralExpr, Program, ReturnStmt, UnaryExpr, VarDecl, VariableExpr
)
from src.parser.recursive_descent import Parser

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples" / "valid"


def parse(source):
    parser = Parser(Lexer(source).tokenize())
    program = parser.parse()
    if parser.errors:
        raise AssertionError(parser.errors)
    return program


class TestTACGenerator(unittest.TestCase):

    def setUp(self):
        self.gen = TACGenerator()

    def test_operand_and_instruction_formatting(self):
        instr = TACInstruction(
            TACOp.ADD,
            TACOperand(OperandKind.TEMP, "t0"),
            TACOperand(OperandKind.VAR, "a"),
            TACOperand(OperandKind.CONST, 5),
        )
        self.assertEqual(instr.format(), "t0 = a + 5")

    def test_temp_and_label_generators_and_reset(self):
        self.assertEqual(str(self.gen.new_temp()), "t0")
        self.assertEqual(str(self.gen.new_temp()), "t1")
        self.assertEqual(str(self.gen.new_label()), "L0")
        self.gen.reset()
        self.assertEqual(str(self.gen.new_temp()), "t0")
        self.assertEqual(str(self.gen.new_label()), "L0")

    def test_helper_emitters(self):
        temp = self.gen.new_temp()
        label = self.gen.new_label()
        self.gen.emit_assign(temp, 10)
        self.gen.emit_if_false(temp, label)
        self.gen.emit_label(label)
        self.gen.emit_return(temp)

        self.assertEqual(
            [i.format() for i in self.gen.get_instructions()],
            ["t0 = 10", "ifFalse t0 goto L0", "L0:", "return t0"],
        )

    def test_bottom_up_binary_and_assignment(self):
        expr = BinaryExpr(
            operator="+",
            left=LiteralExpr(token=None, value=2),
            right=BinaryExpr(
                operator="*",
                left=LiteralExpr(token=None, value=3),
                right=LiteralExpr(token=None, value=4),
            ),
        )
        stmt = AssignStmt(
            token=None,
            target=VariableExpr(token=None, name="x"),
            value=expr,
        )
        lines = [i.format() for i in self.gen.generate(Program([stmt]))]
        self.assertEqual(lines, ["t0 = 3 * 4", "t1 = 2 + t0", "x = t1"])

    def test_if_else_and_function_traversal(self):
        fn = FuncDecl(
            name="check", return_type="int", params=[],
            body=Block(statements=[
                VarDecl(
                    var_type="int",
                    name="a",
                    initializer=LiteralExpr(value=1, token=None),
                ),
                IfStmt(
                    condition=UnaryExpr(
                        operator="!",
                        operand=VariableExpr(name="a", token=None),
                    ),
                    then_block=Block([
                        ReturnStmt(
                            value=LiteralExpr(value=0, token=None),
                            token=None,
                        )
                    ]),
                    else_block=Block([
                        ReturnStmt(
                            value=LiteralExpr(value=1, token=None),
                            token=None,
                        )
                    ]),
                ),
            ]),
        )
        lines = [i.format() for i in self.gen.generate(Program([fn]))]
        self.assertEqual(lines, [
            "func_begin check", "a = 1", "t0 = !a",
            "ifFalse t0 goto L0", "return 0", "goto L1",
            "L0:", "return 1", "L1:", "func_end check",
        ])

    def test_call_expression_emits_params_then_call(self):
        call = CallExpr(
            token=None,
            callee=VariableExpr(name="add", token=None),
            arguments=[
                LiteralExpr(value=1, token=None),
                LiteralExpr(value=2, token=None),
            ],
        )
        lines = [
            i.format()
            for i in self.gen.generate(
                Program([ReturnStmt(value=call, token=None)])
            )
        ]
        self.assertEqual(lines, [
            "param 1", "param 2", "t0 = call add, 2", "return t0"
        ])

    def test_function_parameters_and_method_declaration(self):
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
        lines = [
            i.format()
            for i in self.gen.generate(parse(source))
        ]
        self.assertEqual(lines, [
            "func_begin add", "param_decl int left", "param_decl int right",
            "t0 = left - right", "return t0", "func_end add",
            "class_begin Counter", "func_begin Counter.bump",
            "param_decl int by", "t1 = value - by", "return t1",
            "func_end Counter.bump", "class_end Counter",
        ])


class TestWeek07Integration(unittest.TestCase):

    def setUp(self):
        self.gen = ZaraTACGenerator()

    def test_all_samples_generate_tac(self):
        for filename in (
            "week07_arithmetic.zara",
            "week07_if_else.zara",
            "week07_loops.zara",
            "week07_functions.zara",
        ):
            with self.subTest(sample=filename):
                program = parse((SAMPLES / filename).read_text(encoding="utf-8"))
                self.assertTrue(self.gen.generate(program))

    def test_instructions_have_at_most_three_operands(self):
        program = parse((SAMPLES / "week07_arithmetic.zara").read_text())
        for instr in self.gen.generate(program):
            self.assertLessEqual(
                sum(x is not None for x in (instr.result, instr.arg1, instr.arg2)),
                3,
            )

    def test_temporaries_are_defined_before_use(self):
        program = parse((SAMPLES / "week07_functions.zara").read_text())
        defined = set()
        numbers = set()

        for instr in self.gen.generate(program):
            for operand in (instr.arg1, instr.arg2):
                if operand and operand.kind == OperandKind.TEMP:
                    self.assertIn(operand.value, defined)

            if instr.result and instr.result.kind == OperandKind.TEMP:
                defined.add(instr.result.value)
                numbers.add(int(instr.result.value[1:]))

        self.assertEqual(numbers, set(range(len(numbers))))

    def test_jump_targets_exist_and_are_unique(self):
        program = parse((SAMPLES / "week07_loops.zara").read_text())
        instructions = self.gen.generate(program)

        labels = [
            i.result.value for i in instructions if i.op == TACOp.LABEL
        ]
        targets = [
            i.result.value for i in instructions
            if i.op in (TACOp.GOTO, TACOp.IF_TRUE, TACOp.IF_FALSE)
        ]

        self.assertEqual(len(labels), len(set(labels)))
        self.assertTrue(set(targets).issubset(set(labels)))

    def test_parameters_precede_calls(self):
        program = parse((SAMPLES / "week07_functions.zara").read_text())
        instructions = self.gen.generate(program)

        for index, instr in enumerate(instructions):
            if instr.op == TACOp.CALL:
                count = instr.arg2.value
                params = instructions[index - count:index]
                self.assertEqual(len(params), count)
                self.assertTrue(all(p.op == TACOp.PARAM for p in params))

    def test_printer_numbers_instructions(self):
        output = format_tac([
            TACInstruction(
                TACOp.ASSIGN,
                TACOperand(OperandKind.VAR, "x"),
                TACOperand(OperandKind.CONST, 1),
            )
        ])
        self.assertEqual(output, "1: x = 1")


if __name__ == "__main__":
    unittest.main()
