import unittest

from src.errors.compiler_error import CompilerError, ErrorPhase
from src.errors.error_reporter import ErrorReporter
from src.lexer.lexer import Lexer
from src.oop.class_table import ClassTable
from src.parser.recursive_descent import Parser
from src.semantic.errors import (
    CyclicInheritanceError,
    FunctionValidationError,
    InvalidMemberAccessError,
    InvalidOverrideError,
    RedeclarationError,
    SemanticError,
    TypeMismatchError,
    UndeclaredSymbolError,
    UnknownParentClassError,
)
from src.semantic.extended_analyzer import ExtendedSemanticAnalyzer

ADD = "func int add(int a, int b) { return a - b; }\n"


def analyze(source):
    """Return (analyzer, reporter) after analysing the whole program."""
    parser = Parser(Lexer(source).tokenize())
    tree = parser.parse()
    assert not parser.errors, parser.errors
    reporter = ErrorReporter()
    analyzer = ExtendedSemanticAnalyzer(reporter)
    analyzer.analyze(tree, raise_on_error=False)
    return analyzer, reporter


def in_main(body, prelude=""):
    return f"{prelude}func void main() {{\n{body}\n}}\n"


def kinds(analyzer):
    return [type(error).__name__ for error in analyzer.errors]


class TestMultipleErrors(unittest.TestCase):
    def test_all_independent_errors_are_reported(self):
        analyzer, _ = analyze(in_main(
            'int a = 1;\nint a = 2;\nstring s = "x";\nint b = a - s;\nint c = nope;'
        ))
        self.assertEqual(
            kinds(analyzer),
            ["RedeclarationError", "TypeMismatchError", "UndeclaredSymbolError"],
        )

    def test_analysis_continues_after_a_bad_condition(self):
        analyzer, _ = analyze(in_main(
            'string s = "x";\nif (s > 1) { int a = inside; }'
        ))
        self.assertEqual(kinds(analyzer), ["TypeMismatchError", "UndeclaredSymbolError"])

    def test_analyze_still_raises_the_first_error_by_default(self):
        tree = Parser(Lexer(in_main("int a = x;\nint b = y;")).tokenize()).parse()
        analyzer = ExtendedSemanticAnalyzer()
        with self.assertRaises(UndeclaredSymbolError) as caught:
            analyzer.analyze(tree)
        self.assertIn("'x'", str(caught.exception))
        self.assertEqual(len(analyzer.errors), 2)

    def test_valid_program_has_no_errors(self):
        analyzer, reporter = analyze(ADD + in_main("int r = add(1, 2);"))
        self.assertEqual(analyzer.errors, [])
        self.assertFalse(reporter.has_errors())


class TestNoCascadingErrors(unittest.TestCase):
    def test_undeclared_variable_is_reported_once_per_function(self):
        analyzer, _ = analyze(in_main(
            "int a = x * 2;\nint b = x - 1;\nfloat c = x * x - 3;\nx = 4;"
        ))
        self.assertEqual(kinds(analyzer), ["UndeclaredSymbolError"])

    def test_same_name_is_reported_again_in_another_function(self):
        analyzer, _ = analyze(
            "func void one() { int a = x; }\nfunc void two() { int b = x; }\n"
        )
        self.assertEqual(kinds(analyzer), ["UndeclaredSymbolError"] * 2)

    def test_error_type_is_compatible_with_every_type(self):
        analyzer, _ = analyze(in_main(
            'string s = x;\nint i = x;\nif (x) { i = x - 1; }\nint r = add(x, x);',
            prelude=ADD,
        ))
        self.assertEqual(kinds(analyzer), ["UndeclaredSymbolError"])

    def test_unknown_declared_type_does_not_spread(self):
        analyzer, _ = analyze(in_main("Foo f = 5;\nint a = f - 1;\nf = 7;"))
        self.assertEqual(kinds(analyzer), ["UndeclaredSymbolError"])
        self.assertIn("'Foo'", analyzer.errors[0].message)

    def test_wrong_argument_count_keeps_the_call_result_type(self):
        analyzer, _ = analyze(in_main("int r = add(1);\nstring t = add(1, 2);", ADD))
        self.assertEqual(kinds(analyzer), ["FunctionValidationError", "TypeMismatchError"])

    def test_duplicate_declaration_still_checks_its_initializer(self):
        analyzer, _ = analyze(in_main("int n = 1;\nint n = missing;"))
        self.assertEqual(kinds(analyzer), ["RedeclarationError", "UndeclaredSymbolError"])

    def test_identical_errors_are_not_duplicated(self):
        analyzer, reporter = analyze(in_main("array a[3];\na[\"i\"] = 1;"))
        self.assertEqual(kinds(analyzer), ["TypeMismatchError"])
        self.assertEqual(reporter.error_count, 1)

    def test_error_inside_call_arguments_is_reported_once(self):
        analyzer, _ = analyze(in_main("int z = add(add(1), 2);", ADD))
        self.assertEqual(kinds(analyzer), ["FunctionValidationError"])


class TestErrorCategories(unittest.TestCase):
    def one(self, body, prelude="", expected=None):
        analyzer, _ = analyze(in_main(body, prelude))
        self.assertEqual(len(analyzer.errors), 1, analyzer.errors)
        if expected:
            self.assertIsInstance(analyzer.errors[0], expected)
        return analyzer.errors[0]

    def test_undeclared_variable(self):
        self.one("int a = ghost;", expected=UndeclaredSymbolError)

    def test_redeclaration(self):
        error = self.one("int a = 1;\nint a = 2;", expected=RedeclarationError)
        self.assertEqual((error.line, error.column), (3, 5))

    def test_type_mismatch(self):
        self.one('string s = 1;', expected=TypeMismatchError)

    def test_integer_plus_string(self):
        self.one('string s = "x";\nint a = 1 - s;', expected=TypeMismatchError)

    def test_wrong_argument_count(self):
        self.one("int r = add(1, 2, 3);", ADD, FunctionValidationError)

    def test_wrong_argument_type(self):
        self.one('int r = add(1, "x");', ADD, TypeMismatchError)

    def test_invalid_array_index(self):
        self.one('array a[3];\nint v = a["k"];', expected=TypeMismatchError)

    def test_stack_type_violation(self):
        self.one("stack s;\nint v = s[0];", expected=TypeMismatchError)

    def test_missing_field(self):
        prelude = "class P { int x = 1; }\n"
        error = self.one("P p = new P();\nint v = p.nope;", prelude, InvalidMemberAccessError)
        self.assertIsInstance(error, UndeclaredSymbolError)
        self.assertIn("'nope'", error.message)

    def test_missing_method(self):
        prelude = "class P { int x = 1; }\n"
        self.one("P p = new P();\nint v = p.go();", prelude, InvalidMemberAccessError)

    def test_member_access_on_non_object_does_not_crash(self):
        self.one("int n = 1;\nint v = n.value;", expected=TypeMismatchError)
        self.one("int n = 1;\nint v = n.go();", expected=TypeMismatchError)

    def test_void_function_returning_a_value(self):
        self.one("return 5;", expected=FunctionValidationError)


class TestClassErrors(unittest.TestCase):
    def test_cyclic_inheritance_reports_the_class_position(self):
        analyzer, _ = analyze("class A extends B { }\nclass B extends A { }\n")
        self.assertEqual(kinds(analyzer), ["CyclicInheritanceError"])
        error = analyzer.errors[0]
        self.assertEqual((error.line, error.column), (1, 7))
        self.assertIn("Cyclic inheritance", error.message)

    def test_unknown_parent_class(self):
        analyzer, _ = analyze("class A { }\nclass B extends Ghost { }\n")
        self.assertEqual(kinds(analyzer), ["UnknownParentClassError"])
        error = analyzer.errors[0]
        self.assertEqual(error.line, 2)
        self.assertIn("Unknown parent class 'Ghost'", error.message)

    def test_invalid_override_names_both_classes(self):
        analyzer, _ = analyze(
            "class A { func int f() { return 1; } }\n"
            'class B extends A { func string f() { return "x"; } }\n'
        )
        self.assertEqual(kinds(analyzer), ["InvalidOverrideError"])
        error = analyzer.errors[0]
        self.assertEqual(error.line, 2)
        self.assertIn("in class 'B'", error.message)
        self.assertIn("'A.f'", error.message)

    def test_class_errors_do_not_stop_the_rest_of_the_program(self):
        analyzer, _ = analyze(
            "class A extends A { }\n" + in_main("int a = missing;")
        )
        self.assertEqual(kinds(analyzer), ["CyclicInheritanceError", "UndeclaredSymbolError"])

    def test_class_table_validate_collects_or_raises(self):
        tree = Parser(Lexer("class A extends B { }\nclass B extends A { }\n").tokenize()).parse()
        table = ClassTable()
        for declaration in tree.declarations:
            table.register(declaration)

        errors = []
        table.validate(errors)
        self.assertEqual([type(e) for e in errors], [CyclicInheritanceError])
        table.validate()  # repaired: no cycle left, so nothing is raised

        table = ClassTable()
        for declaration in tree.declarations:
            table.register(declaration)
        with self.assertRaises(CyclicInheritanceError):
            table.validate()


class TestUnifiedFormat(unittest.TestCase):
    SOURCE = in_main(
        'int a = 1;\nint a = 2;\nint b = missing;\nstring s = 1;\narray q[2];\nint c = q["x"];'
    )

    def test_every_error_is_a_located_semantic_compiler_error(self):
        analyzer, _ = analyze(self.SOURCE)
        self.assertGreaterEqual(len(analyzer.errors), 4)
        for error in analyzer.errors:
            self.assertIsInstance(error, SemanticError)
            self.assertIsInstance(error, CompilerError)
            self.assertEqual(error.phase, ErrorPhase.SEMANTIC)
            self.assertGreater(error.line, 0)
            self.assertIsNotNone(error.column)

    def test_reporter_receives_every_error_in_the_unified_format(self):
        analyzer, reporter = analyze(self.SOURCE)
        self.assertEqual(reporter.error_count, len(analyzer.errors))
        for diagnostic in reporter.get_diagnostics():
            self.assertRegex(
                str(diagnostic),
                r"^semantic error \[\w+\] at line \d+, column \d+: .+",
            )

    def test_errors_are_reported_in_source_order(self):
        analyzer, _ = analyze(self.SOURCE)
        lines = [error.line for error in analyzer.errors]
        self.assertEqual(lines, sorted(lines))


if __name__ == "__main__":
    unittest.main()