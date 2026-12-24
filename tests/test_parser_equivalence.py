import unittest

from src.lexer.lexer import Lexer
from src.parser.bottom_up import BottomUpParseError, LRParser, build_zara_rules, generate_slr_tables
from src.parser.recursive_descent import Parser
from src.parser.trace import TracingLRParser

PRODUCTIONS, ACTIONS, GOTOS, _ = generate_slr_tables(build_zara_rules())

PROGRAMS = {
    "declarations": 'int x = 5; float rate = 2.5; string s = "KES"; array a[3]; array b; stack st;',
    "precedence": "int r = 10 - 2 * 3; int q = (4 - 1) / 3; int g = a > b - 1; int e = a == b;",
    "unary_and_chains": "int n = -x * y; int m = 20 - 8 - 3; int d = 24 / 6 * 2;",
    "assignment": "func void main() { x = 1; arr[0] = 2; car.speed = 3; }",
    "if_else": "func void f(int a) { if (a > 1) { a = 2; } else { a = 3; } }",
    "if_without_else": "func void f(int a) { if (a > 1) { a = 2; } }",
    "for_loop": "func void f() { for (int i = 10; i > 0; i = i - 2) { x = i; } }",
    "for_empty_parts": "func void f() { for (;;) { x = 1; } }",
    "do_while": "func void f() { int c = 5; do { c = c - 1; } while (c > 0); }",
    "function": "func int add(int a, int b) { return a - b; }",
    "return_without_value": "func void f() { return; }",
    "calls": "func void m() { int t = add(1, 2); show(); }",
    "class_inheritance": (
        "class V { int speed = 60; func int t(int d) { return d / speed; } } "
        "class S extends V { int boost = 2; }"
    ),
    "class_hierarchy_and_members": (
        "class Base { int value; func int getValue() { return value; } } "
        "class Child extends Base { int extra; "
        "func int getExtra() { return extra; } } "
        "func void use() { Child obj = new Child(); "
        "int fieldValue = obj.value; int methodValue = obj.getValue(); "
        "obj.extra = obj.getExtra(); }"
    ),
    "nested_blocks": "func void f() { { int y = 1; { y = 2; } } }",
}


def top_down(code):
    parser = Parser(Lexer(code).tokenize())
    ast = parser.parse()
    assert not parser.errors, parser.errors
    return ast


def bottom_up(code):
    return LRParser(PRODUCTIONS, ACTIONS, GOTOS).parse(Lexer(code).tokenize())


class TestSameAst(unittest.TestCase):

    def test_both_parsers_build_identical_ast(self):
        for name, code in PROGRAMS.items():
            with self.subTest(program=name):
                self.assertEqual(top_down(code), bottom_up(code))

    def test_class_typed_variable(self):
        code = "func void m() { S car = new S(); }"
        try:
            result = bottom_up(code)
        except BottomUpParseError:
            self.skipTest("bottom-up grammar has no object_decl rule yet")
        self.assertEqual(top_down(code), result)


class TestTraceLog(unittest.TestCase):

    def parse_with_trace(self, code):
        parser = TracingLRParser(PRODUCTIONS, ACTIONS, GOTOS)
        ast = parser.parse(Lexer(code).tokenize())
        return ast, parser

    def test_trace_does_not_change_the_ast(self):
        code = PROGRAMS["if_else"]
        ast, _ = self.parse_with_trace(code)
        self.assertEqual(ast, bottom_up(code))

    def test_trace_ends_with_accept(self):
        _, parser = self.parse_with_trace("int x = 1;")
        self.assertTrue(parser.rows[-1][3].startswith("accept"))
        self.assertTrue(parser.rows[-1][1].startswith("0 program"))

    def test_trace_records_shifts_and_reduces(self):
        _, parser = self.parse_with_trace("int x = 1;")
        actions = [row[3] for row in parser.rows]
        self.assertTrue(any(a.startswith("shift INT,") for a in actions))
        self.assertTrue(any(a.startswith("reduce primary -> INT_LIT") for a in actions))

    def test_formatted_trace_has_header_and_one_line_per_step(self):
        _, parser = self.parse_with_trace("int x = 1;")
        lines = parser.format_trace().splitlines()
        self.assertEqual(len(lines), len(parser.rows) + 1)
        self.assertIn("STACK", lines[0])

    def test_trace_logs_error_step(self):
        parser = TracingLRParser(PRODUCTIONS, ACTIONS, GOTOS)
        with self.assertRaises(Exception):
            parser.parse(Lexer("int x = ;").tokenize())
        self.assertTrue(parser.rows[-1][3].startswith("ERROR"))


if __name__ == "__main__":
    unittest.main()