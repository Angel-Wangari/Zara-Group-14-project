import unittest

from src.lexer.lexer import Lexer, LexicalError
from src.lexer.literals import match_number, match_string
from src.lexer.tokens import TokenType


def lex(source, reporter=None):
    return [(t.type, t.lexeme) for t in Lexer(source, reporter).tokenize()[:-1]]


class TestNumberLiterals(unittest.TestCase):

    def test_integers(self):
        for text in ["0", "7", "1500", "007"]:
            self.assertEqual(match_number(text, 0), (TokenType.INT_LIT, text, True))

    def test_floats(self):
        for text in ["0.16", "1500.0", "3.14159"]:
            self.assertEqual(match_number(text, 0), (TokenType.FLOAT_LIT, text, True))

    def test_numbers_inside_expression(self):
        self.assertEqual(
            lex("x = 2*3.5-1;"),
            [(TokenType.IDENTIFIER, "x"), (TokenType.ASSIGN, "="),
             (TokenType.INT_LIT, "2"), (TokenType.STAR, "*"),
             (TokenType.FLOAT_LIT, "3.5"), (TokenType.MINUS, "-"),
             (TokenType.INT_LIT, "1"), (TokenType.SEMICOLON, ";")],
        )

    def test_array_size_literal(self):
        self.assertIn((TokenType.INT_LIT, "5"), lex("array scores[5];"))

    def test_malformed_numbers(self):
        for text in ["5.", "1.2.3", "12x", "2abc"]:
            self.assertEqual(match_number(text + ";", 0), (TokenType.INVALID, text, False))


class TestStringLiterals(unittest.TestCase):

    def test_simple_and_empty(self):
        self.assertEqual(match_string('"DeKUT"', 0), '"DeKUT"')
        self.assertEqual(match_string('""', 0), '""')

    def test_escaped_quote_does_not_end_string(self):
        text = r'"say \"hi\" now"'
        self.assertEqual(lex(text + ";"), [(TokenType.STRING_LIT, text), (TokenType.SEMICOLON, ";")])

    def test_keywords_inside_string_are_not_tokens(self):
        self.assertEqual(lex('"if while 42"'), [(TokenType.STRING_LIT, '"if while 42"')])

    def test_unterminated_returns_none(self):
        self.assertIsNone(match_string('"abc', 0))

    def test_string_cannot_span_lines(self):
        with self.assertRaisesRegex(LexicalError, "Unterminated string"):
            Lexer('string s = "abc\ndef";').tokenize()


if __name__ == "__main__":
    unittest.main()