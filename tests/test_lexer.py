# TODO: test_lexer.py

import unittest

from src.lexer.lexer import Lexer, LexicalError
from src.lexer.tokens import TokenType


class TestLexerWhitespaceAndComments(unittest.TestCase):

    def test_skips_spaces_and_tabs(self):
        tokens = Lexer("  int\tcount  ;").tokenize()

        self.assertEqual(
            [token.type for token in tokens],
            [TokenType.INT, TokenType.IDENTIFIER, TokenType.SEMICOLON, TokenType.EOF],
        )

    def test_newlines_increment_line_counter(self):
        tokens = Lexer("int a;\nfloat b;").tokenize()

        identifiers = [token for token in tokens if token.type == TokenType.IDENTIFIER]
        self.assertEqual(identifiers[0].line, 1)
        self.assertEqual(identifiers[1].line, 2)

    def test_windows_newline_increments_line_counter_once(self):
        tokens = Lexer("int a;\r\nfloat b;").tokenize()
        identifiers = [token for token in tokens if token.type == TokenType.IDENTIFIER]

        self.assertEqual(identifiers[1].line, 2)

    def test_line_comment_is_skipped(self):
        tokens = Lexer("int a; // this comment is ignored\nfloat b;").tokenize()
        lexemes = [token.lexeme for token in tokens]

        self.assertNotIn("this", lexemes)
        self.assertIn("a", lexemes)
        self.assertIn("b", lexemes)

    def test_hash_line_comment_is_skipped(self):
        tokens = Lexer("int a; # comment\nint b;").tokenize()
        lexemes = [token.lexeme for token in tokens]

        self.assertIn("a", lexemes)
        self.assertIn("b", lexemes)

    def test_block_comment_is_skipped_across_lines(self):
        tokens = Lexer("int a; /* ignored\nacross\nlines */ float b;").tokenize()
        lexemes = [token.lexeme for token in tokens]

        self.assertIn("a", lexemes)
        self.assertIn("b", lexemes)
        self.assertNotIn("ignored", lexemes)
        self.assertEqual(tokens[-1].line, 3)

    def test_unterminated_block_comment_raises_error(self):
        with self.assertRaisesRegex(LexicalError, "Unterminated block comment"):
            Lexer("int a; /* never closes").tokenize()

    def test_comment_markers_inside_string_are_not_comments(self):
        tokens = Lexer('string text = "// /* text */";').tokenize()
        strings = [token for token in tokens if token.type == TokenType.STRING_LIT]

        self.assertEqual(len(strings), 1)
        self.assertEqual(strings[0].lexeme, '"// /* text */"')

    def test_basic_tokens_and_numbers(self):
        tokens = Lexer("for (int i = 0; i > 1.5; i = i - 1)").tokenize()

        self.assertIn(TokenType.FOR, [token.type for token in tokens])
        self.assertIn(TokenType.FLOAT_LIT, [token.type for token in tokens])
        self.assertIn(TokenType.EQUAL_EQUAL if False else TokenType.ASSIGN,
                      [token.type for token in tokens])


    def test_get_next_token_streams_tokens_and_eof(self):
        lexer = Lexer("  int x = 10; // init")
        self.assertEqual(lexer.getNextToken().type, TokenType.INT)
        self.assertEqual(lexer.getNextToken().lexeme, "x")
        self.assertEqual(lexer.getNextToken().type, TokenType.ASSIGN)
        self.assertEqual(lexer.getNextToken().lexeme, "10")
        self.assertEqual(lexer.getNextToken().type, TokenType.SEMICOLON)
        self.assertEqual(lexer.getNextToken().type, TokenType.EOF)


if __name__ == "__main__":
    unittest.main()
