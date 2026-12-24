import unittest
from src.errors.error_reporter import ErrorReporter
from src.lexer.tokens import TokenType
from src.lexer.lexer import Lexer, LexicalError
class TestLexer(unittest.TestCase):

    def test_all_keywords(self):
        source = (
            "int float string array stack void "
            "if else do while for func return "
            "class extends new"
        )

        tokens = Lexer(source).tokenize()

        expected = [
            TokenType.INT, TokenType.FLOAT, TokenType.STRING,
            TokenType.ARRAY, TokenType.STACK, TokenType.VOID,
            TokenType.IF, TokenType.ELSE, TokenType.DO,
            TokenType.WHILE, TokenType.FOR, TokenType.FUNC,
            TokenType.RETURN, TokenType.CLASS, TokenType.EXTENDS,
            TokenType.NEW, TokenType.EOF,
        ]

        self.assertEqual([t.type for t in tokens], expected)

    def test_identifiers(self):
        source = "student student2 _counter total_score"
        tokens = Lexer(source).tokenize()

        self.assertEqual(
            [t.type for t in tokens],
            [TokenType.IDENTIFIER] * 4 + [TokenType.EOF],
        )
        self.assertEqual(
            [t.lexeme for t in tokens[:-1]],
            ["student", "student2", "_counter", "total_score"],
        )

    def test_integer_literals(self):
        tokens = Lexer("10 250 999").tokenize()

        self.assertEqual(
            [t.type for t in tokens],
            [TokenType.INT_LIT] * 3 + [TokenType.EOF],
        )
        self.assertEqual(
            [t.lexeme for t in tokens[:-1]],
            ["10", "250", "999"],
        )

    def test_float_literals(self):
        tokens = Lexer("3.14 0.5 99.99").tokenize()
        self.assertEqual(
            [t.type for t in tokens],
            [TokenType.FLOAT_LIT] * 3 + [TokenType.EOF],
        )

    def test_string_literals(self):
        source = '"hello" "say \\"hi\\""'
        tokens = Lexer(source).tokenize()

        self.assertEqual(
            [t.type for t in tokens],
            [TokenType.STRING_LIT, TokenType.STRING_LIT, TokenType.EOF],
        )

    def test_all_operators(self):
        tokens = Lexer("= == > - * /").tokenize()
        expected = [
            TokenType.ASSIGN, TokenType.EQUAL_EQUAL, TokenType.GREATER,
            TokenType.MINUS, TokenType.STAR, TokenType.SLASH, TokenType.EOF,
        ]
        self.assertEqual([t.type for t in tokens], expected)

    def test_all_delimiters(self):
        tokens = Lexer("; , . ( ) { } [ ]").tokenize()
        expected = [
            TokenType.SEMICOLON, TokenType.COMMA, TokenType.DOT,
            TokenType.LPAREN, TokenType.RPAREN, TokenType.LBRACE,
            TokenType.RBRACE, TokenType.LBRACKET, TokenType.RBRACKET,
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
            TokenType.INT, TokenType.IDENTIFIER, TokenType.SEMICOLON,
            TokenType.INT, TokenType.IDENTIFIER, TokenType.SEMICOLON,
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
        with self.assertRaises(LexicalError):
            Lexer('"Dedan Kimathi University').tokenize()

    def test_unterminated_block_comment(self):
        with self.assertRaises(LexicalError):
            Lexer("int retries = 3; /* unfinished comment").tokenize()
    def test_collects_multiple_illegal_character_errors(self):
        reporter = ErrorReporter()

        tokens = Lexer(
            "int @amount; float $price;",
            reporter,
        ).tokenize()

        self.assertEqual(reporter.error_count, 2)

        messages = reporter.format_all()
        self.assertIn("@", messages)
        self.assertIn("$", messages)

        lexemes = [t.lexeme for t in tokens]
        self.assertIn("amount", lexemes)
        self.assertIn("price", lexemes)

    def test_collects_multiple_different_lexical_errors(self):
        reporter = ErrorReporter()

        source = (
            'int age = 3.14.15;\n'
            'string name = "unfinished\n'
            'float price = 12x;\n'
            'int @count;'
        )

        tokens = Lexer(source, reporter).tokenize()

        self.assertGreaterEqual(reporter.error_count, 3)

        messages = reporter.format_all()
        self.assertIn("Malformed number literal", messages)
        self.assertIn("Unterminated string literal", messages)
        self.assertIn("Illegal character", messages)

        self.assertEqual(tokens[-1].type, TokenType.EOF)
        self.assertIn("price", [t.lexeme for t in tokens])
        self.assertIn("count", [t.lexeme for t in tokens])


class TestLexerWhitespaceAndComments(unittest.TestCase):

    def test_skips_spaces_and_tabs(self):
        tokens = Lexer("  int\tcount  ;").tokenize()
        self.assertEqual(
            [token.type for token in tokens],
            [TokenType.INT, TokenType.IDENTIFIER,
             TokenType.SEMICOLON, TokenType.EOF],
        )

    def test_newlines_increment_line_counter(self):
        tokens = Lexer("int a;\nfloat b;").tokenize()
        identifiers = [
            token for token in tokens
            if token.type == TokenType.IDENTIFIER
        ]
        self.assertEqual(identifiers[0].line, 1)
        self.assertEqual(identifiers[1].line, 2)

    def test_windows_newline_increments_line_counter_once(self):
        tokens = Lexer("int a;\r\nfloat b;").tokenize()
        identifiers = [
            token for token in tokens
            if token.type == TokenType.IDENTIFIER
        ]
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
        strings = [
            token for token in tokens
            if token.type == TokenType.STRING_LIT
        ]

        self.assertEqual(len(strings), 1)
        self.assertEqual(strings[0].lexeme, '"// /* text */"')

    def test_basic_tokens_and_numbers(self):
        tokens = Lexer("for (int i = 0; i > 1.5; i = i - 1)").tokenize()
        token_types = [token.type for token in tokens]

        self.assertIn(TokenType.FOR, token_types)
        self.assertIn(TokenType.FLOAT_LIT, token_types)
        self.assertIn(TokenType.ASSIGN, token_types)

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
