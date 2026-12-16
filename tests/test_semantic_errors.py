import unittest

from src.errors.error_reporter import ErrorPhase, ErrorReporter
from src.semantic.errors import (
    RedeclarationError,
    SemanticError,
    TypeMismatchError,
    UndeclaredSymbolError,
)


class TestSemanticErrors(unittest.TestCase):
    def test_base_error_formats_line_and_column(self):
        error = SemanticError("Invalid semantic operation", 4, 9)

        self.assertEqual(error.message, "Invalid semantic operation")
        self.assertEqual(error.line, 4)
        self.assertEqual(error.column, 9)
        self.assertIn("semantic error [SemanticError] at line 4, column 9", str(error))

    def test_type_mismatch_includes_expected_and_actual_types(self):
        error = TypeMismatchError("integer", "string", 3, context="assignment")

        self.assertEqual(error.expected_type, "integer")
        self.assertEqual(error.actual_type, "string")
        self.assertEqual(error.context, "assignment")
        self.assertIn("Type mismatch in assignment: expected integer, got string", error.message)
        self.assertIn("at line 3:", str(error))

    def test_undeclared_symbol_error_names_symbol(self):
        error = UndeclaredSymbolError("score", 8)

        self.assertEqual(error.name, "score")
        self.assertEqual(error.message, "Undeclared symbol 'score'")
        self.assertIn("at line 8:", str(error))

    def test_redeclaration_error_can_report_previous_declaration(self):
        error = RedeclarationError("score", 8, 2, previous_line=3)

        self.assertEqual(error.name, "score")
        self.assertEqual(error.previous_line, 3)
        self.assertIn("previously declared at line 3", error.message)
        self.assertIn("line 8, column 2", str(error))

    def test_reporter_preserves_semantic_error_type_and_location(self):
        reporter = ErrorReporter()
        diagnostic = reporter.semantic_error(
            UndeclaredSymbolError("score", 8, 4)
        )

        self.assertEqual(diagnostic.phase, ErrorPhase.SEMANTIC)
        self.assertEqual(diagnostic.error_type, "UndeclaredSymbolError")
        self.assertEqual(diagnostic.line, 8)
        self.assertEqual(diagnostic.column, 4)
        self.assertIn(
            "semantic error [UndeclaredSymbolError] at line 8, column 4",
            reporter.format_all(),
        )

    def test_reporter_rejects_non_semantic_exceptions(self):
        with self.assertRaisesRegex(TypeError, "SemanticError"):
            ErrorReporter().semantic_error(ValueError("wrong error type"))


if __name__ == "__main__":
    unittest.main()
