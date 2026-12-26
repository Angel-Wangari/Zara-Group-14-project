import unittest

from src.lexer.lexer import Lexer
from src.lexer.tokens import TokenType
from src.parser.expr_assign import (
    AssignStmt,
    BinaryExpr,
    ExprAssignParser,
    IndexExpr,
    LiteralExpr,
    ParseError,
    UnaryExpr,
    VariableExpr,
)


def parse_expr_from_code(code: str):
    tokens = Lexer(code).tokenize()
    return ExprAssignParser(tokens).parse_expression()


class TestExprAssignParser(unittest.TestCase):
    def test_multiplicative_binds_tighter_than_minus(self):
        expr = parse_expr_from_code("10 - 2 * 3")
        self.assertIsInstance(expr, BinaryExpr)
        self.assertEqual(expr.operator.type, TokenType.MINUS)
        self.assertIsInstance(expr.left, LiteralExpr)
        self.assertEqual(expr.left.value, 10)
        self.assertIsInstance(expr.right, BinaryExpr)
        self.assertEqual(expr.right.operator.type, TokenType.STAR)

    def test_left_associative_chaining_for_minus_and_slash(self):
        sub_expr = parse_expr_from_code("20 - 8 - 3")
        self.assertIsInstance(sub_expr, BinaryExpr)
        self.assertEqual(sub_expr.operator.type, TokenType.MINUS)
        self.assertIsInstance(sub_expr.left, BinaryExpr)
        self.assertEqual(sub_expr.left.operator.type, TokenType.MINUS)
        self.assertEqual(sub_expr.right.value, 3)

        mul_div_expr = parse_expr_from_code("24 / 6 * 2")
        self.assertIsInstance(mul_div_expr, BinaryExpr)
        self.assertEqual(mul_div_expr.operator.type, TokenType.STAR)
        self.assertIsInstance(mul_div_expr.left, BinaryExpr)
        self.assertEqual(mul_div_expr.left.operator.type, TokenType.SLASH)

    def test_parentheses_override_precedence(self):
        expr = parse_expr_from_code("(10 - 2) * 3")
        self.assertIsInstance(expr, BinaryExpr)
        self.assertEqual(expr.operator.type, TokenType.STAR)
        self.assertIsInstance(expr.left, BinaryExpr)
        self.assertEqual(expr.left.operator.type, TokenType.MINUS)

    def test_relational_operators_and_equality(self):
        eq_expr = parse_expr_from_code("x == 5")
        self.assertIsInstance(eq_expr, BinaryExpr)
        self.assertEqual(eq_expr.operator.type, TokenType.EQUAL_EQUAL)

        gt_expr = parse_expr_from_code("count > 2 - 1")
        self.assertIsInstance(gt_expr, BinaryExpr)
        self.assertEqual(gt_expr.operator.type, TokenType.GREATER)
        self.assertIsInstance(gt_expr.right, BinaryExpr)
        self.assertEqual(gt_expr.right.operator.type, TokenType.MINUS)

    def test_unary_minus_float_and_string_literals(self):
        float_expr = parse_expr_from_code("3.5 * -2")
        self.assertIsInstance(float_expr, BinaryExpr)
        self.assertEqual(float_expr.left.value, 3.5)
        self.assertIsInstance(float_expr.right, UnaryExpr)
        self.assertEqual(float_expr.right.operator.type, TokenType.MINUS)

        str_expr = parse_expr_from_code('"ready"')
        self.assertIsInstance(str_expr, LiteralExpr)
        self.assertEqual(str_expr.value, "ready")

    def test_unary_minus_and_variable_assignment(self):
        tokens = Lexer("x = -4 * 2;").tokenize()
        stmt = ExprAssignParser(tokens).parse_assignment()
        self.assertIsInstance(stmt, AssignStmt)
        self.assertIsInstance(stmt.target, VariableExpr)
        self.assertEqual(stmt.target.name, "x")
        self.assertIsInstance(stmt.value, BinaryExpr)
        self.assertEqual(stmt.value.operator.type, TokenType.STAR)
        self.assertIsInstance(stmt.value.left, UnaryExpr)
        self.assertEqual(stmt.value.left.operator.type, TokenType.MINUS)

    def test_indexed_and_nested_array_assignment(self):
        tokens = Lexer("grid[i][1] = 20 / 4;").tokenize()
        stmt = ExprAssignParser(tokens).parse_assignment()
        self.assertIsInstance(stmt, AssignStmt)
        self.assertIsInstance(stmt.target, IndexExpr)
        self.assertIsInstance(stmt.target.target, IndexExpr)
        self.assertEqual(stmt.target.target.target.name, "grid")
        self.assertIsInstance(stmt.value, BinaryExpr)
        self.assertEqual(stmt.value.operator.type, TokenType.SLASH)

    def test_invalid_assignments_and_expressions_raise_parse_error(self):
        with self.assertRaises(ParseError):
            ExprAssignParser(Lexer("x = 5").tokenize()).parse_assignment()

        with self.assertRaises(ParseError):
            ExprAssignParser(Lexer("= 5;").tokenize()).parse_assignment()

        with self.assertRaises(ParseError):
            parse_expr_from_code("(10 - 2")


if __name__ == "__main__":
    unittest.main()
