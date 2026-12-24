import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from src.errors.compiler_error import CompilerError, ErrorPhase
from src.errors.error_reporter import ErrorReporter
from src.lexer.lexer import Lexer
from src.lexer.tokens import Token, TokenType
from src.main import main as compiler_main
from src.parser.bottom_up import (
    BottomUpParseError,
    LRParser,
    build_zara_rules,
    generate_slr_tables,
)
from src.parser.expr_assign import ParseError
from src.parser.recursive_descent import Parser
from src.parser.trace import TracingLRParser

UNIFIED_PARSE_RE = r"^syntax error \[ParseError\] at line \d+, column \d+: .+"
UNIFIED_LR_RE = r"^syntax error \[BottomUpParseError\] at line \d+, column \d+: .+"


def parse_top_down(source: str):
    reporter = ErrorReporter()
    tokens = Lexer(source, reporter).tokenize()
    parser = Parser(tokens, reporter=reporter)
    ast = parser.parse()
    return ast, parser, reporter


class TestTopDownSyntaxRecovery(unittest.TestCase):
    def test_missing_semicolon_records_unified_error_and_resumes(self):
        source = """
        func void main() {
            int a = 1
            int b = 2;
            return;
        }
        """
        ast, parser, reporter = parse_top_down(source)

        self.assertGreaterEqual(len(parser.errors), 1)
        self.assertEqual(reporter.error_count, len(parser.errors))
        func = ast.declarations[0]
        # Resumes after the missing semicolon and parses subsequent statements
        self.assertGreaterEqual(len(func.body.statements), 1)
        for err in parser.errors:
            self.assertIsInstance(err, ParseError)
            self.assertIsInstance(err, CompilerError)
            self.assertEqual(err.phase, ErrorPhase.SYNTAX)
            self.assertRegex(str(err), UNIFIED_PARSE_RE)
        for diag in reporter.get_diagnostics():
            self.assertRegex(str(diag), UNIFIED_PARSE_RE)

    def test_malformed_if_header_recovers_and_parses_body_and_else(self):
        source = """
        func void main() {
            if (x > 1 {
                int a = 1;
            } else {
                int b = 2;
            }
            return;
        }
        """
        ast, parser, reporter = parse_top_down(source)

        self.assertGreaterEqual(len(parser.errors), 1)
        self.assertTrue(reporter.has_errors())
        self.assertRegex(str(parser.errors[0]), UNIFIED_PARSE_RE)
        func = ast.declarations[0]
        # Should still have recovered the if statement (and its body/else) plus return
        self.assertGreaterEqual(len(func.body.statements), 2)

    def test_malformed_for_header_recovers_and_parses_following_statement(self):
        source = """
        func void main() {
            for (int i = 0 i > 0; i = i - 1) {
                i = 0;
            }
            int done = 1;
            return;
        }
        """
        ast, parser, reporter = parse_top_down(source)

        self.assertGreaterEqual(len(parser.errors), 1)
        self.assertTrue(reporter.has_errors())
        self.assertRegex(str(parser.errors[0]), UNIFIED_PARSE_RE)
        func = ast.declarations[0]
        self.assertGreaterEqual(len(func.body.statements), 2)

    def test_malformed_do_while_recovers_and_continues(self):
        source = """
        func void main() {
            do {
                int x = 1;
            } while (x > 0
            int y = 2;
            return;
        }
        """
        ast, parser, reporter = parse_top_down(source)

        self.assertGreaterEqual(len(parser.errors), 1)
        self.assertTrue(reporter.has_errors())
        self.assertRegex(str(parser.errors[0]), UNIFIED_PARSE_RE)
        func = ast.declarations[0]
        self.assertGreaterEqual(len(func.body.statements), 2)

    def test_class_body_recovers_after_bad_field(self):
        source = """
        class Demo {
            int broken = ;
            int ok = 5;
            func int get() {
                return ok;
            }
        }
        """
        ast, parser, reporter = parse_top_down(source)

        self.assertGreaterEqual(len(parser.errors), 1)
        self.assertEqual(len(ast.declarations), 1)
        cls = ast.declarations[0]
        self.assertGreaterEqual(len(cls.members), 2)
        for diag in reporter.get_diagnostics():
            self.assertRegex(str(diag), UNIFIED_PARSE_RE)

    def test_empty_token_stream_does_not_crash(self):
        reporter = ErrorReporter()
        parser = Parser([], reporter=reporter)
        ast = parser.parse()
        self.assertEqual(ast.declarations, [])
        self.assertEqual(parser.errors, [])


class TestBottomUpSyntaxRecovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rules = build_zara_rules()
        cls.productions, cls.action_table, cls.goto_table, _ = generate_slr_tables(rules)

    def _make_parser(self, reporter=None):
        return LRParser(
            self.productions, self.action_table, self.goto_table, reporter=reporter
        )

    def test_no_action_entry_reports_unified_error_and_recovers_at_keyword(self):
        tokens = [
            Token(TokenType.INT, "int", 1, 1),
            Token(TokenType.IDENTIFIER, "x", 1, 5),
            Token(TokenType.ASSIGN, "=", 1, 7),
            Token(TokenType.INT_LIT, "10", 1, 9),
            # Missing semicolon before next statement keyword `int`
            Token(TokenType.INT, "int", 2, 1),
            Token(TokenType.IDENTIFIER, "y", 2, 5),
            Token(TokenType.ASSIGN, "=", 2, 7),
            Token(TokenType.INT_LIT, "20", 2, 9),
            Token(TokenType.SEMICOLON, ";", 2, 11),
            Token(TokenType.EOF, "", 2, 12),
        ]
        reporter = ErrorReporter()
        parser = self._make_parser(reporter=reporter)
        ast, errors = parser.parse_with_recovery(tokens)

        self.assertGreaterEqual(len(errors), 1)
        self.assertEqual(reporter.error_count, len(errors))
        self.assertIsNotNone(ast)
        for err in errors:
            self.assertIsInstance(err, BottomUpParseError)
            self.assertIsInstance(err, CompilerError)
            self.assertEqual(err.phase, ErrorPhase.SYNTAX)
            self.assertRegex(str(err), UNIFIED_LR_RE)
        for diag in reporter.get_diagnostics():
            self.assertRegex(str(diag), UNIFIED_LR_RE)

    def test_severely_malformed_tokens_do_not_crash_with_traceback(self):
        tokens = [
            Token(TokenType.RBRACE, "}", 1, 1),
            Token(TokenType.RPAREN, ")", 1, 2),
            Token(TokenType.SEMICOLON, ";", 1, 3),
            Token(TokenType.IF, "if", 2, 1),
            Token(TokenType.LBRACE, "{", 2, 4),
            Token(TokenType.INT, "int", 3, 5),
            Token(TokenType.SEMICOLON, ";", 3, 8),
            Token(TokenType.RBRACE, "}", 4, 1),
            Token(TokenType.EOF, "", 4, 2),
        ]
        reporter = ErrorReporter()
        parser = self._make_parser(reporter=reporter)
        _, errors = parser.parse_with_recovery(tokens)

        self.assertGreaterEqual(len(errors), 1)
        self.assertTrue(reporter.has_errors())
        for err in errors:
            self.assertRegex(str(err), UNIFIED_LR_RE)

    def test_tracing_lr_parser_supports_recovery_and_reporter(self):
        tokens = [
            Token(TokenType.INT, "int", 1, 1),
            Token(TokenType.SEMICOLON, ";", 1, 4),
            Token(TokenType.INT, "int", 2, 1),
            Token(TokenType.IDENTIFIER, "ok", 2, 5),
            Token(TokenType.SEMICOLON, ";", 2, 7),
            Token(TokenType.EOF, "", 2, 8),
        ]
        reporter = ErrorReporter()
        parser = TracingLRParser(
            self.productions, self.action_table, self.goto_table, reporter=reporter
        )
        _, errors = parser.parse_with_recovery(tokens)

        self.assertGreaterEqual(len(errors), 1)
        self.assertTrue(reporter.has_errors())
        self.assertIn("recover", parser.format_trace())
        for diag in reporter.get_diagnostics():
            self.assertRegex(str(diag), UNIFIED_LR_RE)

    def test_empty_tokens_recovery_returns_none_without_crashing(self):
        reporter = ErrorReporter()
        parser = self._make_parser(reporter=reporter)
        ast, errors = parser.parse_with_recovery([])
        self.assertIsNone(ast)
        self.assertEqual(errors, [])


class TestMainPipelineUnifiedSyntaxErrors(unittest.TestCase):
    SAMPLE = str(Path("samples/invalid/parser_missing_semicolon.zara"))

    def _run_cli(self, parser_mode: str):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = compiler_main([self.SAMPLE, "--parser", parser_mode, "--no-codegen"])
        return code, buf.getvalue()

    def test_topdown_cli_reports_unified_syntax_error_without_traceback(self):
        code, out = self._run_cli("topdown")
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", out)
        self.assertIn("syntax error [ParseError] at line", out)

    def test_bottomup_cli_reports_unified_syntax_error_without_traceback(self):
        code, out = self._run_cli("bottomup")
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", out)
        self.assertIn("syntax error [BottomUpParseError] at line", out)


if __name__ == "__main__":
    unittest.main()
