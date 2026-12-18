import unittest

from lexer.lexer import Lexer
from parser.recursive_descent import Parser
from src.translation.loops import BreakStmt, ContinueStmt, LoopTranslator, TranslationError


def build(source):
    parser = Parser(Lexer(source).tokenize())
    tree = parser.parse()
    assert not parser.errors, parser.errors
    return tree


def body_of(tree):
    return tree.declarations[0].body


def translate(tree):
    translator = LoopTranslator()
    result = translator.translate(tree)
    return translator.get_code(), result


def inner_code(code):
    return code[code.index("begin_function f()") + 1:code.index("end_function f")]


class TestDoWhile(unittest.TestCase):

    def test_exact_code(self):
        tree = build("func void f() { int c = 5; do { c = c - 1; } while (c > 0); }")
        code, _ = translate(tree)
        self.assertEqual(inner_code(code), [
            "declare int c", "c = 5",
            "L1:", "t1 = c - 1", "c = t1",
            "L2:", "t2 = c > 0", "if t2 goto L1",
            "L3:",
        ])

    def test_body_runs_before_condition_and_jump_goes_back(self):
        tree = build("func void f() { do { x = 1; } while (x > 0); }")
        code, _ = translate(tree)
        self.assertLess(code.index("x = 1"), code.index("t1 = x > 0"))
        self.assertLess(code.index("L1:"), code.index("x = 1"))
        self.assertGreater(code.index("if t1 goto L1"), code.index("t1 = x > 0"))

    def test_next_label_is_the_exit_label(self):
        tree = build("func void f() { do { x = 1; } while (x > 0); }")
        loop = body_of(tree).statements[0]
        translator = LoopTranslator()
        translator.translate(tree)
        result = translator.visit(loop)
        self.assertEqual(result.code[-1], f"{result.next_label}:")


class TestFor(unittest.TestCase):

    def test_exact_code(self):
        tree = build("func void f() { for (int i = 0; i > 3; i = i - 1) { x = i; } }")
        code, _ = translate(tree)
        self.assertEqual(inner_code(code), [
            "declare int i", "i = 0",
            "L1:", "t1 = i > 3", "if t1 goto L2", "goto L4",
            "L2:", "x = i",
            "L3:", "t2 = i - 1", "i = t2", "goto L1",
            "L4:",
        ])

    def test_execution_order(self):
        tree = build("func void f() { for (int i = 0; i > 3; i = i - 1) { x = i; } }")
        code, _ = translate(tree)
        order = ["i = 0", "L1:", "t1 = i > 3", "x = i", "L3:", "i = t2", "goto L1", "L4:"]
        positions = [code.index(item) for item in order]
        self.assertEqual(positions, sorted(positions))

    def test_without_condition_runs_forever(self):
        tree = build("func void f() { for (;;) { x = 1; } }")
        code, _ = translate(tree)
        self.assertEqual(inner_code(code), ["L1:", "x = 1", "L2:", "goto L1", "L3:"])

    def test_without_init_and_update(self):
        tree = build("func void f() { for (; x > 0;) { x = 1; } }")
        code, _ = translate(tree)
        self.assertEqual(inner_code(code)[0], "L1:")
        self.assertNotIn("declare", " ".join(code))

    def test_next_label_is_the_exit_label(self):
        tree = build("func void f() { for (;;) { x = 1; } }")
        translator = LoopTranslator()
        translator.translate(tree)
        result = translator.visit(body_of(tree).statements[0])
        self.assertEqual(result.code[-1], f"{result.next_label}:")


class TestNestedLoops(unittest.TestCase):

    SOURCE = (
        "func void f() { for (int i = 0; i > 3; i = i - 1) "
        "{ do { x = x - 1; } while (x > 0); } }"
    )

    def test_labels_are_unique(self):
        code, _ = translate(build(self.SOURCE))
        labels = [line for line in code if line.endswith(":") and line.startswith("L")]
        self.assertEqual(len(labels), len(set(labels)))
        self.assertEqual(len(labels), 7)

    def test_inner_loop_is_inside_outer_body(self):
        code, _ = translate(build(self.SOURCE))
        self.assertLess(code.index("L2:"), code.index("L5:"))
        self.assertLess(code.index("L7:"), code.index("L3:"))

    def test_break_and_continue_target_the_innermost_loop(self):
        tree = build(self.SOURCE)
        outer = body_of(tree).statements[0]
        inner = outer.body.statements[0]
        inner.body.statements.insert(0, BreakStmt())
        inner.body.statements.append(ContinueStmt())
        outer.body.statements.append(BreakStmt())
        code, _ = translate(tree)
        self.assertEqual(code[code.index("L5:") + 1], "goto L7")
        self.assertIn("goto L6", code)
        self.assertEqual(code[code.index("L7:") + 1], "goto L4")

    def test_continue_in_for_loop_jumps_to_update(self):
        tree = build("func void f() { for (int i = 0; i > 3; i = i - 1) { x = 1; } }")
        body_of(tree).statements[0].body.statements.append(ContinueStmt())
        code, _ = translate(tree)
        self.assertEqual(code[code.index("x = 1") + 1], "goto L3")

    def test_break_inside_if_inside_loop(self):
        tree = build("func void f() { for (;;) { if (x > 1) { y = 1; } } }")
        loop = body_of(tree).statements[0]
        loop.body.statements[0].then_block.statements.append(BreakStmt())
        code, _ = translate(tree)
        self.assertEqual(code[code.index("y = 1") + 1], "goto L3")

    def test_labels_after_loop_are_not_reused_by_the_next_statement(self):
        tree = build("func void f() { do { x = 1; } while (x > 0); for (;;) { y = 1; } }")
        code, _ = translate(tree)
        labels = [line for line in code if line.endswith(":") and line.startswith("L")]
        self.assertEqual(labels, ["L1:", "L2:", "L3:", "L4:", "L5:", "L6:"])


class TestBreakContinueErrors(unittest.TestCase):

    def test_break_outside_loop(self):
        tree = build("func void f() { x = 1; }")
        body_of(tree).statements.append(BreakStmt())
        with self.assertRaisesRegex(TranslationError, "'break' used outside a loop"):
            translate(tree)

    def test_continue_outside_loop(self):
        tree = build("func void f() { x = 1; }")
        body_of(tree).statements.append(ContinueStmt())
        with self.assertRaisesRegex(TranslationError, "'continue' used outside a loop"):
            translate(tree)

    def test_break_after_a_loop_has_ended_is_still_an_error(self):
        tree = build("func void f() { for (;;) { x = 1; } }")
        body_of(tree).statements.append(BreakStmt())
        with self.assertRaises(TranslationError):
            translate(tree)

    def test_loop_stack_is_empty_after_translation(self):
        tree = build("func void f() { do { x = 1; } while (x > 0); }")
        translator = LoopTranslator()
        translator.translate(tree)
        self.assertEqual(translator._loops(), [])


if __name__ == "__main__":
    unittest.main()