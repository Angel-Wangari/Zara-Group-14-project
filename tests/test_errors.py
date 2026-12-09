# TODO: test_errors.py

import unittest

from src.errors.error_reporter import ErrorPhase, ErrorReporter
from src.errors.recovery import PanicModeRecovery
from src.lexer.lexer import Lexer, LexicalError
from src.lexer.tokens import TokenType


class TestErrorReporter(unittest.TestCase):

    def setUp(self):
        self.reporter = ErrorReporter()

    def test_reporter_starts_without_errors(self):
        self.assertFalse(self.reporter.has_errors())
        self.assertEqual(self.reporter.error_count, 0)

    def test_add_and_format_all_error_phases(self):
        self.reporter.lexical("Invalid character '@'", 2, 5)
        self.reporter.syntax("Expected ';'", 3, 12)
        self.reporter.semantic("Undeclared variable 'name'", 4, 1)

        diagnostics = self.reporter.get_diagnostics()
        self.assertEqual(self.reporter.error_count, 3)
        self.assertTrue(self.reporter.has_errors())
        self.assertEqual(diagnostics[0].phase, ErrorPhase.LEXICAL)
        self.assertIn("line 2, column 5", str(diagnostics[0]))
        self.assertIn("semantic error", self.reporter.format_all())

    def test_clear_removes_diagnostics(self):
        self.reporter.semantic("Type mismatch", 7)
        self.reporter.clear()

        self.assertFalse(self.reporter.has_errors())
        self.assertEqual(self.reporter.error_count, 0)


class TestLexerErrorDetection(unittest.TestCase):

    def test_invalid_character_is_reported_and_remains_recoverable(self):
        reporter = ErrorReporter()
        tokens = Lexer("int @amount;", reporter).tokenize()

        self.assertIn(TokenType.INVALID, [token.type for token in tokens])
        self.assertTrue(reporter.has_errors())
        self.assertEqual(reporter.error_count, 1)
        self.assertEqual(reporter.get_diagnostics()[0].phase, ErrorPhase.LEXICAL)
        self.assertIn("Invalid character", reporter.format_all())

    def test_unterminated_comment_is_reported(self):
        reporter = ErrorReporter()
        Lexer("int amount; /* unfinished", reporter).tokenize()

        self.assertTrue(reporter.has_errors())
        self.assertIn("Unterminated block comment", reporter.format_all())

    def test_unterminated_string_is_reported(self):
        reporter = ErrorReporter()
        Lexer('string name = "Zara', reporter).tokenize()

        self.assertTrue(reporter.has_errors())
        self.assertIn("Unterminated string literal", reporter.format_all())

    def test_default_lexer_still_raises_unterminated_errors(self):
        with self.assertRaises(LexicalError):
            Lexer("int amount; /* unfinished").tokenize()


class TestPanicModeRecovery(unittest.TestCase):

    def setUp(self):
        self.recovery = PanicModeRecovery()

    def test_skip_invalid_token_moves_one_position(self):
        tokens = Lexer("int @ amount;").tokenize()
        position = 1

        recovered = self.recovery.skip_invalid_token(tokens, position)

        self.assertEqual(recovered, 2)

    def test_synchronize_at_semicolon(self):
        tokens = Lexer("bad ?? @ @ ;").tokenize()

        position = self.recovery.synchronize(tokens, 0)

        self.assertLess(position, len(tokens))
        self.assertEqual(tokens[position].lexeme, ";")

    def test_recover_statement_advances_after_semicolon(self):
        tokens = Lexer("bad ?? ; int amount;").tokenize()

        position = self.recovery.recover_statement(tokens, 0)

        self.assertLess(position, len(tokens))
        self.assertIn(tokens[position].lexeme, ("int", ";", "EOF"))


if __name__ == "__main__":
    unittest.main()
