import unittest

from lexer.tokens import Token, TokenType
from parser.ast_nodes import (
    AssignStmt,
    BinaryExpr,
    LiteralExpr,
    NewExpr,
    Program,
    VarDecl,
    VariableExpr,
)
from parser.bottom_up import (
    BottomUpParseError,
    LRParser,
    build_zara_rules,
    generate_slr_tables,
)


class TestBottomUpParser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = build_zara_rules()
        cls.productions, cls.action_table, cls.goto_table, cls.conflicts = generate_slr_tables(
            cls.rules
        )
        cls.parser = LRParser(cls.productions, cls.action_table, cls.goto_table)

    def test_tables_and_conflicts_generated(self):
        self.assertGreater(len(self.productions), 50)
        self.assertGreater(len(self.action_table), 0)
        self.assertGreater(len(self.goto_table), 0)
        self.assertEqual(len(self.conflicts), 5)

    def test_parses_variable_declaration_ast(self):
        tokens = [
            Token(TokenType.INT, "int", 1, 1),
            Token(TokenType.IDENTIFIER, "count", 1, 5),
            Token(TokenType.SEMICOLON, ";", 1, 11),
            Token(TokenType.EOF, "", 1, 12),
        ]
        program = self.parser.parse(tokens)
        self.assertIsInstance(program, Program)
        self.assertEqual(len(program.declarations), 1)
        decl = program.declarations[0]
        self.assertIsInstance(decl, VarDecl)
        self.assertEqual(decl.name.lexeme, "count")

    def test_parses_object_variable_declaration(self):
        tokens = [
            Token(TokenType.IDENTIFIER, "SportsCar", 1, 1),
            Token(TokenType.IDENTIFIER, "car", 1, 11),
            Token(TokenType.ASSIGN, "=", 1, 15),
            Token(TokenType.NEW, "new", 1, 17),
            Token(TokenType.IDENTIFIER, "SportsCar", 1, 21),
            Token(TokenType.LPAREN, "(", 1, 30),
            Token(TokenType.RPAREN, ")", 1, 31),
            Token(TokenType.SEMICOLON, ";", 1, 32),
            Token(TokenType.EOF, "", 1, 33),
        ]
        program = self.parser.parse(tokens)
        self.assertIsInstance(program, Program)
        decl = program.declarations[0]
        self.assertIsInstance(decl, VarDecl)
        self.assertEqual(decl.var_type.lexeme, "SportsCar")
        self.assertEqual(decl.name.lexeme, "car")
        self.assertIsInstance(decl.initializer, NewExpr)

    def test_parses_function_with_assignment_and_expression(self):
        tokens = [
            Token(TokenType.FUNC, "func", 1, 1),
            Token(TokenType.VOID, "void", 1, 6),
            Token(TokenType.IDENTIFIER, "main", 1, 11),
            Token(TokenType.LPAREN, "(", 1, 15),
            Token(TokenType.RPAREN, ")", 1, 16),
            Token(TokenType.LBRACE, "{", 1, 18),
            Token(TokenType.IDENTIFIER, "x", 2, 5),
            Token(TokenType.ASSIGN, "=", 2, 7),
            Token(TokenType.INT_LIT, "10", 2, 9),
            Token(TokenType.MINUS, "-", 2, 12),
            Token(TokenType.INT_LIT, "3", 2, 14),
            Token(TokenType.STAR, "*", 2, 16),
            Token(TokenType.INT_LIT, "2", 2, 18),
            Token(TokenType.SEMICOLON, ";", 2, 19),
            Token(TokenType.RBRACE, "}", 3, 1),
            Token(TokenType.EOF, "", 3, 2),
        ]
        program = self.parser.parse(tokens)
        self.assertIsInstance(program, Program)
        func = program.declarations[0]
        stmt = func.body.statements[0]
        self.assertIsInstance(stmt, AssignStmt)
        self.assertIsInstance(stmt.target, VariableExpr)
        self.assertEqual(stmt.target.name, "x")
        self.assertIsInstance(stmt.value, BinaryExpr)
        self.assertEqual(stmt.value.operator.type, TokenType.MINUS)
        self.assertIsInstance(stmt.value.left, LiteralExpr)
        self.assertIsInstance(stmt.value.right, BinaryExpr)
        self.assertEqual(stmt.value.right.operator.type, TokenType.STAR)

    def test_invalid_token_raises_bottom_up_parse_error(self):
        tokens = [
            Token(TokenType.INT, "int", 1, 1),
            Token(TokenType.SEMICOLON, ";", 1, 4),
            Token(TokenType.EOF, "", 1, 5),
        ]
        with self.assertRaises(BottomUpParseError):
            self.parser.parse(tokens)


if __name__ == "__main__":
    unittest.main()
