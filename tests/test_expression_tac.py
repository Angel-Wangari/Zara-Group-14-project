import unittest

from src.lexer.lexer import Lexer
from src.lexer.tokens import Token, TokenType
from src.parser.ast_nodes import BinaryExpr, LiteralExpr
from src.parser.recursive_descent import Parser
from src.ir.expression_tac import ExpressionTACGenerator
from src.ir.tac_generator import OperandKind, TACOp, TACOperand


def build(source):
    parser = Parser(Lexer(source).tokenize())
    tree = parser.parse()
    assert not parser.errors, parser.errors
    return tree


def instructions(source):
    generator = ExpressionTACGenerator()
    generator.generate(build(source))
    return [i for i in generator.instructions if i.op not in (TACOp.FUNC_BEGIN, TACOp.FUNC_END)]


def tac(source):
    return [i.format() for i in instructions("func void f() { " + source + " }")]


class TestArithmetic(unittest.TestCase):

    def test_precedence_multiplication_first(self):
        self.assertEqual(tac("int r = 10 - 2 * 3;"), ["t0 = 2 * 3", "t1 = 10 - t0", "r = t1"])

    def test_parentheses_override_precedence(self):
        self.assertEqual(tac("int q = (4 - 1) / 3;"), ["t0 = 4 - 1", "t1 = t0 / 3", "q = t1"])

    def test_subtraction_is_left_associative(self):
        self.assertEqual(tac("int m = 20 - 8 - 3;"), ["t0 = 20 - 8", "t1 = t0 - 3", "m = t1"])

    def test_division_and_multiplication_are_left_associative(self):
        self.assertEqual(tac("int d = 24 / 6 * 2;"), ["t0 = 24 / 6", "t1 = t0 * 2", "d = t1"])

    def test_each_operator_maps_to_its_opcode(self):
        ops = {"a * b": TACOp.MUL, "a / b": TACOp.DIV, "a - b": TACOp.SUB}
        for expression, opcode in ops.items():
            with self.subTest(expression=expression):
                self.assertEqual(instructions(f"func void f() {{ x = {expression}; }}")[0].op, opcode)

    def test_unary_minus(self):
        self.assertEqual(tac("int n = -x * y;"), ["t0 = -x", "t1 = t0 * y", "n = t1"])

    def test_unary_minus_on_a_parenthesised_expression(self):
        self.assertEqual(tac("x = -(a - b);"), ["t0 = a - b", "t1 = -t0", "x = t1"])

    def test_deeply_nested_expression_is_flattened(self):
        self.assertEqual(
            tac("x = ((a - b) * (c - d)) / (e - f);"),
            ["t0 = a - b", "t1 = c - d", "t2 = t0 * t1", "t3 = e - f", "t4 = t2 / t3", "x = t4"],
        )

    def test_float_and_string_constants(self):
        self.assertEqual(tac('float r = 2.5 * 2; string s = "hi";'), ["t0 = 2.5 * 2", "r = t0", 's = "hi"'])


class TestRelational(unittest.TestCase):

    def test_equality(self):
        self.assertEqual(tac("int e = a == b;"), ["t0 = a == b", "e = t0"])

    def test_greater_than_with_arithmetic_operand(self):
        self.assertEqual(tac("int g = a > b - 1;"), ["t0 = b - 1", "t1 = a > t0", "g = t1"])

    def test_equality_binds_looser_than_greater_than(self):
        self.assertEqual(tac("x = a > b == c;"), ["t0 = a > b", "t1 = t0 == c", "x = t1"])

    def test_relational_opcodes(self):
        self.assertEqual(instructions("func void f() { x = a > b; }")[0].op, TACOp.GT)
        self.assertEqual(instructions("func void f() { x = a == b; }")[0].op, TACOp.EQ)


class TestFlatteningRules(unittest.TestCase):

    SOURCE = (
        "func void f() { int r = 10 - 2 * 3; x = ((a - b) * (c - d)) / (e - f); "
        "int g = a > b - 1; arr[i - 1] = x * 2; int y = arr[2] - arr[i]; }"
    )

    def test_at_most_three_operands_per_instruction(self):
        for instruction in instructions(self.SOURCE):
            used = [o for o in (instruction.result, instruction.arg1, instruction.arg2) if o]
            self.assertLessEqual(len(used), 3)

    def test_temporaries_are_defined_before_use(self):
        defined = set()
        for instruction in instructions(self.SOURCE):
            for operand in (instruction.arg1, instruction.arg2):
                if operand is not None and operand.kind == OperandKind.TEMP:
                    self.assertIn(operand.value, defined, instruction.format())
            if instruction.result is not None and instruction.result.kind == OperandKind.TEMP:
                defined.add(instruction.result.value)

    def test_temporaries_are_numbered_in_order_without_reuse(self):
        results = [
            i.result.value for i in instructions(self.SOURCE)
            if i.result is not None and i.result.kind == OperandKind.TEMP
        ]
        self.assertEqual(results, [f"t{n}" for n in range(len(results))])

    def test_operands_are_never_expressions(self):
        for instruction in instructions(self.SOURCE):
            for operand in (instruction.result, instruction.arg1, instruction.arg2):
                if operand is not None:
                    self.assertIsInstance(operand, TACOperand)
                    self.assertNotIn("Token", str(operand))


class TestAssignment(unittest.TestCase):

    def test_variable_assignment(self):
        self.assertEqual(tac("x = a - b * c;"), ["t0 = b * c", "t1 = a - t0", "x = t1"])

    def test_assignment_of_a_constant(self):
        self.assertEqual(tac("x = 5;"), ["x = 5"])

    def test_declaration_with_and_without_initializer(self):
        self.assertEqual(tac("int a; int b = 2;"), ["b = 2"])

    def test_global_declaration_uses_the_variable_name(self):
        generator = ExpressionTACGenerator()
        generator.generate(build("int g = 5;"))
        self.assertEqual([i.format() for i in generator.instructions], ["g = 5"])

    def test_array_element_store(self):
        self.assertEqual(tac("arr[i - 1] = x * 2;"), ["t0 = i - 1", "t1 = x * 2", "arr[t0] = t1"])

    def test_array_element_load(self):
        self.assertEqual(tac("int y = arr[2] - arr[i];"),
                         ["t0 = arr[2]", "t1 = arr[i]", "t2 = t0 - t1", "y = t2"])

    def test_nested_index(self):
        self.assertEqual(tac("int y = a[b[1]];"), ["t0 = b[1]", "t1 = a[t0]", "y = t1"])

    def test_member_store_and_load(self):
        self.assertEqual(tac("car.speed = 3; int t = car.speed - 1;"),
                         ["car.speed = 3", "t0 = car.speed", "t1 = t0 - 1", "t = t1"])

    def test_array_and_stack_declarations(self):
        self.assertEqual(tac("array a[5]; array b; stack s;"),
                         ["a = alloc_array any, 5", "b = alloc_array any, 0", "s = new stack"])

    def test_stack_variable_used_in_an_assignment(self):
        self.assertEqual(tac("stack s; stack t; t = s;"), ["s = new stack", "t = new stack", "t = s"])


class TestCallExpressions(unittest.TestCase):

    def test_arguments_are_evaluated_before_outer_params_and_call(self):
        self.assertEqual(
            tac("int result = outer(inner(3 - 1), 5 - 2);"),
            [
                "t0 = 3 - 1",
                "param t0",
                "t1 = call inner, 1",
                "t2 = 5 - 2",
                "param t1",
                "param t2",
                "t3 = call outer, 2",
                "result = t3",
            ],
        )

    def test_method_call_uses_member_path_without_loading_member(self):
        self.assertEqual(
            tac("int time = car.fastTravel(240 - 1);"),
            [
                "t0 = 240 - 1",
                "param t0",
                "t1 = call car.fastTravel, 1",
                "time = t1",
            ],
        )


class TestSynthesisedCodeAndPlace(unittest.TestCase):

    def expression(self, source):
        tree = build(f"func void f() {{ x = {source}; }}")
        generator = ExpressionTACGenerator()
        statement = tree.declarations[0].body.statements[0]
        return generator.translate_expression(statement.value)

    def test_place_is_the_temporary_holding_the_result(self):
        code, place = self.expression("a - b * c")
        self.assertEqual([i.format() for i in code], ["t0 = b * c", "t1 = a - t0"])
        self.assertEqual(place, TACOperand(OperandKind.TEMP, "t1"))
        self.assertEqual(code[-1].result, place)

    def test_variable_has_no_code_and_is_its_own_place(self):
        code, place = self.expression("a")
        self.assertEqual(code, [])
        self.assertEqual(place, TACOperand(OperandKind.VAR, "a"))

    def test_constant_has_no_code_and_is_its_own_place(self):
        code, place = self.expression("7")
        self.assertEqual(code, [])
        self.assertEqual(place, TACOperand(OperandKind.CONST, 7))

    def test_parent_uses_the_child_place(self):
        code, place = self.expression("(a - b) * 2")
        self.assertEqual(code[-1].arg1, code[0].result)
        self.assertEqual(code[-1].result, place)

    def test_index_expression_place(self):
        code, place = self.expression("arr[i]")
        self.assertEqual(code[0].op, TACOp.LOAD_INDEX)
        self.assertEqual(code[0].result, place)


class TestErrors(unittest.TestCase):

    def test_unsupported_operator(self):
        node = BinaryExpr(
            left=LiteralExpr(1, Token(TokenType.INT_LIT, "1", 1, 1)),
            operator=Token(TokenType.MINUS, "@", 1, 3),
            right=LiteralExpr(2, Token(TokenType.INT_LIT, "2", 1, 5)),
        )
        with self.assertRaisesRegex(ValueError, "Unsupported binary operator"):
            ExpressionTACGenerator().visit(node)


if __name__ == "__main__":
    unittest.main()