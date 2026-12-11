import unittest

from lexer.lexer import Lexer
from lexer.tokens import TokenType
from parser.expr_assign import (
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

    def test_indexed_array_assignment(self):
        tokens = Lexer("items[1] = 20 / 4;").tokenize()
        stmt = ExprAssignParser(tokens).parse_assignment()
        self.assertIsInstance(stmt, AssignStmt)
        self.assertIsInstance(stmt.target, IndexExpr)
        self.assertEqual(stmt.target.target.name, "items")
        self.assertIsInstance(stmt.value, BinaryExpr)
        self.assertEqual(stmt.value.operator.type, TokenType.SLASH)

    def test_missing_semicolon_or_unclosed_paren_raises_parse_error(self):
        with self.assertRaises(ParseError):
            ExprAssignParser(Lexer("x = 5").tokenize()).parse_assignment()

        with self.assertRaises(ParseError):
            parse_expr_from_code("(10 - 2")


if __name__ == "__main__":
    unittest.main()
