import unittest

from src.lexer.lexer import Lexer
from src.parser.recursive_descent import Parser
from src.errors.error_reporter import ErrorReporter
from src.semantic.errors import (
    FunctionValidationError,
    RedeclarationError,
    TypeMismatchError,
    UndeclaredSymbolError,
)
from src.semantic.type_checker import SemanticAnalyzer


def analyze(source, reporter=None):
    tree = Parser(Lexer(source).tokenize()).parse()
    return SemanticAnalyzer(reporter).analyze(tree)


class TestSemanticPipeline(unittest.TestCase):
    def test_scopes_types_functions_and_class_members_work_together(self):
        source = """
            class Car {
                int speed;
                func int readSpeed() { return speed; }
            }
            func int subtract(int left, int right) { return left - right; }
            func void main() {
                Car car = new Car();
                int result = subtract(8, 3);
                {
                    float result = car.readSpeed();
                    result = 1;
                }
                result = subtract(result, 1);
                return;
            }
        """

        self.assertIsNone(analyze(source))

    def test_rejects_undeclared_variable(self):
        with self.assertRaises(UndeclaredSymbolError):
            analyze("func void main() { value = 1; }")

    def test_rejects_incompatible_assignment(self):
        with self.assertRaises(TypeMismatchError):
            analyze('func void main() { int value = "text"; }')

    def test_rejects_function_argument_count_mismatch(self):
        source = """
            func int add(int left, int right) { return left - right; }
            func void main() { add(1); }
        """
        with self.assertRaises(FunctionValidationError):
            analyze(source)

    def test_rejects_function_argument_type_mismatch(self):
        source = """
            func int add(int left) { return left; }
            func void main() { add("wrong"); }
        """
        with self.assertRaises(TypeMismatchError):
            analyze(source)

    def test_rejects_return_type_mismatch(self):
        with self.assertRaises(TypeMismatchError):
            analyze('func int wrong() { return "text"; }')

    def test_requires_non_void_functions_to_return_on_every_path(self):
        source = """
            func int maybe(int condition) {
                if (condition > 0) { return 1; }
            }
        """
        with self.assertRaises(FunctionValidationError):
            analyze(source)

    def test_rejects_same_scope_redeclaration(self):
        with self.assertRaises(RedeclarationError):
            analyze("func void main() { int value; int value; }")

    def test_reports_semantic_error_before_propagating_it(self):
        reporter = ErrorReporter()
        with self.assertRaises(UndeclaredSymbolError):
            analyze("func void main() { missing; }", reporter)

        diagnostic = reporter.get_diagnostics()[0]
        self.assertEqual(diagnostic.error_type, "UndeclaredSymbolError")
        self.assertEqual(diagnostic.phase.value, "semantic")


if __name__ == "__main__":
    unittest.main()
