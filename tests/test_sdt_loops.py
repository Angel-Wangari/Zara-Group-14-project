import unittest

from src.lexer.lexer import Lexer
from src.parser.recursive_descent import Parser
from src.translation.loops import LoopTranslator


def build(source):
    parser = Parser(Lexer(source).tokenize())
    tree = parser.parse()
    assert not parser.errors, parser.errors
    return tree


def translate(source):
    tree = build(source)
    translator = LoopTranslator()
    translator.translate(tree)
    code = translator.get_code()
    return code[code.index("begin_function f()") + 1:code.index("end_function f")]


def labels_in(code):
    return [line for line in code if line.startswith("L") and line.endswith(":")]


class TestDoWhile(unittest.TestCase):

    def test_exact_code(self):
        code = translate("func void f() { int c = 5; do { c = c - 1; } while (c > 0); }")
        self.assertEqual(code, [
            "declare int c", "c = 5",
            "L1:", "t1 = c - 1", "c = t1",
            "t2 = c > 0", "if t2 goto L1",
        ])

    def test_body_runs_before_condition(self):
        code = translate("func void f() { do { x = 1; } while (x > 0); }")
        self.assertLess(code.index("L1:"), code.index("x = 1"))
        self.assertLess(code.index("x = 1"), code.index("t1 = x > 0"))

    def test_conditional_jump_goes_back_to_the_start_label(self):
        code = translate("func void f() { do { x = 1; } while (x > 0); }")
        self.assertEqual(code[-1], "if t1 goto L1")

    def test_body_with_several_statements_keeps_order(self):
        code = translate("func void f() { do { a = 1; b = 2; c = 3; } while (c > 0); }")
        self.assertEqual(code[:4], ["L1:", "a = 1", "b = 2", "c = 3"])


class TestFor(unittest.TestCase):

    def test_exact_code(self):
        code = translate("func void f() { for (int i = 0; i > 3; i = i - 1) { x = i; } }")
        self.assertEqual(code, [
            "declare int i", "i = 0",
            "L1:", "t1 = i > 3", "if t1 goto L2", "goto L3",
            "L2:", "x = i",
            "t2 = i - 1", "i = t2", "goto L1",
            "L3:",
        ])

    def test_execution_order(self):
        code = translate("func void f() { for (int i = 0; i > 3; i = i - 1) { x = i; } }")
        order = ["i = 0", "L1:", "t1 = i > 3", "L2:", "x = i", "i = t2", "goto L1", "L3:"]
        positions = [code.index(item) for item in order]
        self.assertEqual(positions, sorted(positions))

    def test_without_condition_runs_forever(self):
        code = translate("func void f() { for (;;) { x = 1; } }")
        self.assertEqual(code, ["L1:", "x = 1", "goto L1", "L2:"])

    def test_without_init_and_update(self):
        code = translate("func void f() { for (; x > 0;) { x = 1; } }")
        self.assertEqual(code[0], "L1:")
        self.assertNotIn("declare", " ".join(code))

    def test_next_label_is_the_exit_label(self):
        tree = build("func void f() { for (;;) { x = 1; } }")
        translator = LoopTranslator()
        translator.translate(tree)
        result = translator.visit(tree.declarations[0].body.statements[0])
        self.assertEqual(result.code[-1], f"{result.next_label}:")


class TestNestedLoops(unittest.TestCase):

    SOURCE = (
        "func void f() { for (int i = 0; i > 3; i = i - 1) "
        "{ do { x = x - 1; } while (x > 0); } }"
    )

    def test_labels_are_unique(self):
        labels = labels_in(translate(self.SOURCE))
        self.assertEqual(len(labels), len(set(labels)))
        self.assertEqual(len(labels), 4)

    def test_inner_loop_is_inside_outer_body(self):
        code = translate(self.SOURCE)
        self.assertLess(code.index("L2:"), code.index("L4:"))
        self.assertLess(code.index("if t3 goto L4"), code.index("goto L1"))

    def test_inner_jump_targets_the_inner_label(self):
        code = translate(self.SOURCE)
        self.assertIn("if t3 goto L4", code)
        self.assertIn("goto L1", code)

    def test_two_loops_in_a_row_do_not_share_labels(self):
        code = translate("func void f() { do { x = 1; } while (x > 0); for (;;) { y = 1; } }")
        self.assertEqual(labels_in(code), ["L1:", "L2:", "L3:"])

    def test_do_while_inside_do_while(self):
        code = translate("func void f() { do { do { x = 1; } while (x > 0); } while (y > 0); }")
        self.assertEqual(labels_in(code), ["L1:", "L2:"])
        self.assertLess(code.index("L2:"), code.index("if t1 goto L2"))
        self.assertLess(code.index("if t1 goto L2"), code.index("if t2 goto L1"))


if __name__ == "__main__":
    unittest.main()