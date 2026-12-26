import unittest

from src.lexer.lexer import Lexer
from src.lexer.ops_delims_types import match_data_type, match_delimiter, match_operator
from src.lexer.tokens import TokenType


class TestOpsDelimsAndDataTypes(unittest.TestCase):
    def test_double_char_operator_matched_before_single_assign(self):
        self.assertEqual(match_operator("==", 0), ("==", TokenType.EQUAL_EQUAL, 2))
        self.assertEqual(match_operator("=", 0), ("=", TokenType.ASSIGN, 1))

        tokens = Lexer("a == b; a = b;").tokenize()
        types = [t.type for t in tokens if t.type != TokenType.EOF]
        self.assertIn(TokenType.EQUAL_EQUAL, types)
        self.assertIn(TokenType.ASSIGN, types)

    def test_all_single_char_operators(self):
        cases = {
            "=": TokenType.ASSIGN,
            "*": TokenType.STAR,
            "/": TokenType.SLASH,
            "-": TokenType.MINUS,
            ">": TokenType.GREATER,
        }
        for op, expected in cases.items():
            self.assertEqual(match_operator(op, 0), (op, expected, 1))

    def test_all_delimiters(self):
        cases = {
            ";": TokenType.SEMICOLON,
            ",": TokenType.COMMA,
            ".": TokenType.DOT,
            "(": TokenType.LPAREN,
            ")": TokenType.RPAREN,
            "{": TokenType.LBRACE,
            "}": TokenType.RBRACE,
            "[": TokenType.LBRACKET,
            "]": TokenType.RBRACKET,
        }
        for delim, expected in cases.items():
            self.assertEqual(match_delimiter(delim, 0), (delim, expected, 1))

    def test_custom_and_standard_data_types(self):
        self.assertEqual(match_data_type("array"), TokenType.ARRAY)
        self.assertEqual(match_data_type("stack"), TokenType.STACK)
        self.assertEqual(match_data_type("int"), TokenType.INT)
        self.assertEqual(match_data_type("float"), TokenType.FLOAT)
        self.assertEqual(match_data_type("string"), TokenType.STRING)
        self.assertEqual(match_data_type("void"), TokenType.VOID)
        self.assertIsNone(match_data_type("customVar"))


if __name__ == "__main__":
    unittest.main()
