import unittest

from src.lexer.lexer import Lexer
from src.parser.recursive_descent import Parser
from src.semantic.errors import (
    FunctionValidationError,
    TypeMismatchError,
    UndeclaredSymbolError,
)
from src.semantic.extended_analyzer import ExtendedSemanticAnalyzer

ADD = "func int add(int a, int b) { return a - b; } "
VEHICLE = "class Vehicle { int speed = 60; func int travelTime(int d) { return d * speed; } } "


def analyze(source):
    parser = Parser(Lexer(source).tokenize())
    tree = parser.parse()
    assert not parser.errors, parser.errors
    return ExtendedSemanticAnalyzer().analyze(tree)


class TestFunctionCalls(unittest.TestCase):

    def test_valid_call(self):
        self.assertIsNone(analyze(ADD + "func void m() { int t = add(1, 2); }"))

    def test_too_few_arguments(self):
        with self.assertRaisesRegex(FunctionValidationError, "expects 2 argument"):
            analyze(ADD + "func void m() { int t = add(1); }")

    def test_too_many_arguments(self):
        with self.assertRaisesRegex(FunctionValidationError, "got 3"):
            analyze(ADD + "func void m() { int t = add(1, 2, 3); }")

    def test_wrong_argument_type(self):
        with self.assertRaisesRegex(TypeMismatchError, "argument 2 to 'add'"):
            analyze(ADD + 'func void m() { int t = add(1, "x"); }')

    def test_float_argument_for_int_parameter(self):
        with self.assertRaises(TypeMismatchError):
            analyze(ADD + "func void m() { int t = add(1, 2.5); }")

    def test_undeclared_function(self):
        with self.assertRaises(UndeclaredSymbolError):
            analyze("func void m() { int t = nope(1); }")

    def test_void_result_cannot_be_used(self):
        with self.assertRaises(TypeMismatchError):
            analyze("func void v() { return; } func void m() { int t = v(); }")

    def test_method_call_checks_arguments(self):
        source = VEHICLE + "func void m() { Vehicle c = new Vehicle(); int t = c.travelTime(); }"
        with self.assertRaises(FunctionValidationError):
            analyze(source)

    def test_inherited_method_through_object(self):
        source = (
            VEHICLE + "class Car extends Vehicle { int b; } "
            "func void m() { Car c = new Car(); int t = c.travelTime(10); }"
        )
        self.assertIsNone(analyze(source))

    def test_inherited_method_arguments_are_checked(self):
        source = (
            VEHICLE + "class Car extends Vehicle { int b; } "
            'func void m() { Car c = new Car(); int t = c.travelTime("x"); }'
        )
        with self.assertRaises(TypeMismatchError):
            analyze(source)

    def test_inherited_method_called_inside_subclass(self):
        source = VEHICLE + "class Car extends Vehicle { func int h() { return travelTime(5); } }"
        self.assertIsNone(analyze(source))

    def test_method_calling_sibling_method(self):
        source = "class A { func int f() { return 1; } func int g() { return f(); } }"
        self.assertIsNone(analyze(source))

    def test_method_calling_global_function(self):
        source = ADD + "class A { func int g() { return add(1, 2); } }"
        self.assertIsNone(analyze(source))


class TestArrays(unittest.TestCase):

    def test_valid_sizes(self):
        self.assertIsNone(analyze("array a[3]; array b; func void m() { }"))

    def test_zero_size(self):
        with self.assertRaisesRegex(TypeMismatchError, "positive array size"):
            analyze("array a[0]; func void m() { }")

    def test_negative_size(self):
        with self.assertRaisesRegex(TypeMismatchError, "positive array size"):
            analyze("array a[-2]; func void m() { }")

    def test_float_size(self):
        with self.assertRaisesRegex(TypeMismatchError, "integer array size"):
            analyze("array a[2.5]; func void m() { }")

    def test_local_array_size_is_checked(self):
        with self.assertRaises(TypeMismatchError):
            analyze("func void m() { array a[0]; }")

    def test_integer_index_expressions(self):
        source = "func int k() { return 1; } array a[5]; func void m() { int i = 1; a[i - 1] = 2; a[i * 2] = 3; a[k()] = 4; }"
        self.assertIsNone(analyze(source))

    def test_float_index(self):
        with self.assertRaisesRegex(TypeMismatchError, "index"):
            analyze("array a[3]; func void m() { a[1.5] = 1; }")

    def test_string_index(self):
        with self.assertRaisesRegex(TypeMismatchError, "index"):
            analyze('array a[3]; func void m() { a["x"] = 1; }')

    def test_cannot_index_an_integer(self):
        with self.assertRaisesRegex(TypeMismatchError, "indexing"):
            analyze("func void m() { int x = 1; x[0] = 2; }")

    def test_element_type_is_fixed_by_first_assignment(self):
        with self.assertRaisesRegex(TypeMismatchError, "element of array 'a'"):
            analyze('array a[3]; func void m() { a[0] = 1; a[1] = "x"; }')

    def test_same_type_elements(self):
        self.assertIsNone(analyze("array a[3]; func void m() { a[0] = 1; a[1] = 2; }"))

    def test_float_array_accepts_integers(self):
        self.assertIsNone(analyze("array a[2]; func void m() { a[0] = 2.5; a[1] = 3; }"))

    def test_integer_array_rejects_floats(self):
        with self.assertRaises(TypeMismatchError):
            analyze("array a[2]; func void m() { a[0] = 1; a[1] = 2.5; }")

    def test_reading_an_element_uses_its_type(self):
        with self.assertRaisesRegex(TypeMismatchError, "initializer for 'y'"):
            analyze('array a[3]; func void m() { a[0] = "x"; int y = a[0]; }')

    def test_shadowed_array_has_its_own_element_type(self):
        source = 'array a[2]; func void m() { a[0] = 1; { array a[2]; a[0] = "s"; } }'
        self.assertIsNone(analyze(source))

    def test_array_field_in_class(self):
        with self.assertRaises(TypeMismatchError):
            analyze('class A { array xs[3]; func void f() { xs[0] = 1; xs[1] = "s"; } }')


class TestStacks(unittest.TestCase):

    def test_stack_assigned_to_stack(self):
        self.assertIsNone(analyze("stack s; stack t; func void m() { s = t; }"))

    def test_stack_assigned_integer(self):
        with self.assertRaisesRegex(TypeMismatchError, "expected stack, got integer"):
            analyze("stack s; func void m() { s = 5; }")

    def test_stack_used_as_integer(self):
        with self.assertRaises(TypeMismatchError):
            analyze("stack s; func void m() { int x = s; }")

    def test_stack_in_arithmetic(self):
        with self.assertRaises(TypeMismatchError):
            analyze("stack s; func void m() { int x = s - 1; }")

    def test_stack_cannot_be_indexed(self):
        with self.assertRaisesRegex(TypeMismatchError, "expected array, got stack"):
            analyze("stack s; func void m() { s[0] = 1; }")

    def test_stack_field_cannot_be_indexed(self):
        with self.assertRaises(TypeMismatchError):
            analyze("class A { stack st; func void f() { st[0] = 1; } }")

    def test_stack_and_array_are_not_interchangeable(self):
        with self.assertRaises(TypeMismatchError):
            analyze("stack s; array a; func void m() { a = s; }")

    def test_stack_parameter(self):
        self.assertIsNone(analyze("func void f(stack s) { return; } stack q; func void m() { f(q); }"))

    def test_stack_parameter_rejects_integer(self):
        with self.assertRaisesRegex(TypeMismatchError, "argument 1 to 'f'"):
            analyze("func void f(stack s) { return; } func void m() { f(3); }")

    def test_stack_return_type(self):
        self.assertIsNone(analyze("func stack f() { stack s; return s; }"))
        with self.assertRaises(TypeMismatchError):
            analyze("func stack f() { return 1; }")


if __name__ == "__main__":
    unittest.main()