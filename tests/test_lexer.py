
import unittest

from src.lexer.lexer import Lexer, LexicalError
from src.lexer.tokens import TokenType
from src.errors.error_reporter import ErrorReporter


class TestLexer(unittest.TestCase):

    def test_all_keywords(self):
        source = (
            "int float string array stack void "
            "if else do while for func return "
            "class extends new"
        )

        tokens = Lexer(source).tokenize()

        expected = [
            TokenType.INT,
            TokenType.FLOAT,
            TokenType.STRING,
            TokenType.ARRAY,
            TokenType.STACK,
            TokenType.VOID,
            TokenType.IF,
            TokenType.ELSE,
            TokenType.DO,
            TokenType.WHILE,
            TokenType.FOR,
            TokenType.FUNC,
            TokenType.RETURN,
            TokenType.CLASS,
            TokenType.EXTENDS,
            TokenType.NEW,
            TokenType.EOF,
        ]

        self.assertEqual([t.type for t in tokens], expected)

    def test_identifiers(self):
        source = "student student2 _counter total_score"

        tokens = Lexer(source).tokenize()

        self.assertEqual(
            [t.type for t in tokens],
            [
                TokenType.IDENTIFIER,
                TokenType.IDENTIFIER,
                TokenType.IDENTIFIER,
                TokenType.IDENTIFIER,
                TokenType.EOF,
            ],
        )

        self.assertEqual(
            [t.lexeme for t in tokens[:-1]],
            ["student", "student2", "_counter", "total_score"],
        )

    def test_integer_literals(self):
        tokens = Lexer("10 250 999").tokenize()

        self.assertEqual(
            [t.type for t in tokens],
            [
                TokenType.INT_LIT,
                TokenType.INT_LIT,
                TokenType.INT_LIT,
                TokenType.EOF,
            ],
        )

        self.assertEqual(
            [t.lexeme for t in tokens[:-1]],
            ["10", "250", "999"],
        )

    def test_float_literals(self):
        tokens = Lexer("3.14 0.5 99.99").tokenize()

        self.assertEqual(
            [t.type for t in tokens],
            [
                TokenType.FLOAT_LIT,
                TokenType.FLOAT_LIT,
                TokenType.FLOAT_LIT,
                TokenType.EOF,
            ],
        )

    def test_string_literals(self):
        source = '"hello" "say \\"hi\\""'

        tokens = Lexer(source).tokenize()

        self.assertEqual(
            [t.type for t in tokens],
            [
                TokenType.STRING_LIT,
                TokenType.STRING_LIT,
                TokenType.EOF,
            ],
        )

    def test_all_operators(self):
        source = "= == > - * /"

        tokens = Lexer(source).tokenize()

        expected = [
            TokenType.ASSIGN,
            TokenType.EQUAL_EQUAL,
            TokenType.GREATER,
            TokenType.MINUS,
            TokenType.STAR,
            TokenType.SLASH,
            TokenType.EOF,
        ]

        self.assertEqual([t.type for t in tokens], expected)

    def test_all_delimiters(self):
        source = "; , . ( ) { } [ ]"

        tokens = Lexer(source).tokenize()

        expected = [
            TokenType.SEMICOLON,
            TokenType.COMMA,
            TokenType.DOT,
            TokenType.LPAREN,
            TokenType.RPAREN,
            TokenType.LBRACE,
            TokenType.RBRACE,
            TokenType.LBRACKET,
            TokenType.RBRACKET,
            TokenType.EOF,
        ]

        self.assertEqual([t.type for t in tokens], expected)

    def test_line_and_block_comments_are_ignored(self):
        source = (
            "int a; // first comment\n"
            "# second comment\n"
            "/* block comment */\n"
            "int b;"
        )

        tokens = Lexer(source).tokenize()

        expected = [
            TokenType.INT,
            TokenType.IDENTIFIER,
            TokenType.SEMICOLON,
            TokenType.INT,
            TokenType.IDENTIFIER,
            TokenType.SEMICOLON,
            TokenType.EOF,
        ]

        self.assertEqual([t.type for t in tokens], expected)

    def test_token_line_and_column(self):
        tokens = Lexer("int value;").tokenize()

        self.assertEqual(tokens[0].line, 1)
        self.assertEqual(tokens[0].column, 1)

        self.assertEqual(tokens[1].line, 1)
        self.assertEqual(tokens[1].column, 5)

        self.assertEqual(tokens[2].line, 1)
        self.assertEqual(tokens[2].column, 10)

    def test_eof_token(self):
        tokens = Lexer("").tokenize()

        self.assertEqual(len(tokens), 1)
        self.assertEqual(tokens[0].type, TokenType.EOF)

    def test_get_next_token(self):
        lexer = Lexer("int number;")

        self.assertEqual(lexer.getNextToken().type, TokenType.INT)
        self.assertEqual(lexer.getNextToken().type, TokenType.IDENTIFIER)
        self.assertEqual(lexer.getNextToken().type, TokenType.SEMICOLON)
        self.assertEqual(lexer.getNextToken().type, TokenType.EOF)

    def test_invalid_character(self):
        reporter = ErrorReporter()
        tokens = Lexer("@", reporter).tokenize()

        self.assertEqual(tokens[0].type, TokenType.INVALID)
        self.assertEqual(tokens[0].lexeme, "@")
        self.assertTrue(reporter.has_errors())

    def test_malformed_number(self):
        reporter = ErrorReporter()
        tokens = Lexer("12x", reporter).tokenize()

        self.assertEqual(tokens[0].type, TokenType.INVALID)
        self.assertEqual(tokens[0].lexeme, "12x")
        self.assertTrue(reporter.has_errors())

    def test_unterminated_string(self):
        source = '"Dedan Kimathi University'

        with self.assertRaises(LexicalError):
            Lexer(source).tokenize()

    def test_unterminated_block_comment(self):
        source = "int retries = 3; /* unfinished comment"

        with self.assertRaises(LexicalError):
            Lexer(source).tokenize()


if __name__ == "__main__":
    unittest.main()
