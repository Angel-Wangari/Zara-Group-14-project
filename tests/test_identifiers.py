import unittest

from src.lexer.identifiers import is_keyword, lookup_keyword, match_identifier
from src.lexer.lexer import Lexer
from src.lexer.tokens import TokenType


def lex(source, reporter=None):
    return [(t.type, t.lexeme) for t in Lexer(source, reporter).tokenize()[:-1]]


class TestIdentifiers(unittest.TestCase):

    def test_valid_names(self):
        for name in ["x", "count", "_tmp", "total2", "max_retries", "computeTotal"]:
            self.assertEqual(match_identifier(name, 0), (TokenType.IDENTIFIER, name))

    def test_stops_at_non_word_character(self):
        self.assertEqual(match_identifier("recordEvent(x)", 0), (TokenType.IDENTIFIER, "recordEvent"))

    def test_no_match_on_digit_or_symbol(self):
        self.assertIsNone(match_identifier("2abc", 0))
        self.assertIsNone(match_identifier("@x", 0))

    def test_keyword_prefix_is_still_identifier(self):
        for name in ["iffy", "format", "integerValue", "newCount", "returns"]:
            self.assertEqual(lex(name), [(TokenType.IDENTIFIER, name)])

    def test_column_tracking(self):
        tokens = Lexer("int   total;").tokenize()
        self.assertEqual((tokens[1].lexeme, tokens[1].column), ("total", 7))


class TestKeywordLookup(unittest.TestCase):

    def test_every_grammar_keyword(self):
        expected = {
            "int": TokenType.INT, "float": TokenType.FLOAT, "string": TokenType.STRING,
            "array": TokenType.ARRAY, "stack": TokenType.STACK, "void": TokenType.VOID,
            "if": TokenType.IF, "else": TokenType.ELSE, "do": TokenType.DO,
            "while": TokenType.WHILE, "for": TokenType.FOR, "func": TokenType.FUNC,
            "return": TokenType.RETURN, "class": TokenType.CLASS,
            "extends": TokenType.EXTENDS, "new": TokenType.NEW,
        }
        for word, token_type in expected.items():
            self.assertEqual(lookup_keyword(word), token_type)
            self.assertEqual(lex(word), [(token_type, word)])

    def test_keywords_are_case_sensitive(self):
        self.assertFalse(is_keyword("If"))
        self.assertEqual(lex("Int"), [(TokenType.IDENTIFIER, "Int")])


if __name__ == "__main__":
    unittest.main()