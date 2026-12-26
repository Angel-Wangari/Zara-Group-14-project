import unittest

from src.lexer.lexer import Lexer
from src.parser.recursive_descent import Parser
from src.ir.control_flow_tac import ControlFlowTACGenerator
from src.ir.tac_generator import TACOp


def generate_tac(body: str):
    source = f"func void main() {{ {body} }}"
    parser = Parser(Lexer(source).tokenize())
    ast = parser.parse()
    assert not parser.errors, parser.errors
    gen = ControlFlowTACGenerator()
    return gen.generate(ast)


def defined_labels(instructions):
    return [str(i.result) for i in instructions if i.op == TACOp.LABEL]


def jump_targets(instructions):
    jump_ops = {TACOp.GOTO, TACOp.IF_TRUE, TACOp.IF_FALSE}
    return [str(i.result) for i in instructions if i.op in jump_ops]


class TestControlFlowTAC(unittest.TestCase):
    def test_if_without_else_uses_single_end_label(self):
        code = generate_tac("integer x = 5; if (x > 0) { x = 1; }")
        text = [i.format() for i in code]

        self.assertEqual(defined_labels(code), ["L0"])
        self.assertEqual(jump_targets(code), ["L0"])
        self.assertIn("ifFalse t0 goto L0", text)
        self.assertIn("x = 1", text)
        self.assertLess(text.index("x = 1"), text.index("L0:"))

    def test_if_else_emits_conditional_jump_and_goto(self):
        code = generate_tac("integer x = 10; if (x > 0) { x = 1; } else { x = 2; }")
        text = [i.format() for i in code]

        self.assertEqual(defined_labels(code), ["L0", "L1"])
        self.assertIn("ifFalse t0 goto L0", text)
        self.assertIn("goto L1", text)
        self.assertLess(text.index("x = 1"), text.index("goto L1"))
        self.assertLess(text.index("goto L1"), text.index("L0:"))
        self.assertLess(text.index("L0:"), text.index("x = 2"))
        self.assertLess(text.index("x = 2"), text.index("L1:"))

    def test_for_loop_full_structure(self):
        code = generate_tac("integer s = 0; for (integer i = 5; i > 0; i = i - 1) { s = s - i; }")
        text = [i.format() for i in code]

        self.assertEqual(defined_labels(code), ["L0", "L1"])
        self.assertLess(text.index("i = 5"), text.index("L0:"))
        self.assertLess(text.index("L0:"), text.index("ifFalse t0 goto L1"))
        self.assertLess(text.index("ifFalse t0 goto L1"), text.index("s = t1"))
        self.assertLess(text.index("s = t1"), text.index("i = t2"))
        self.assertLess(text.index("i = t2"), text.index("goto L0"))
        self.assertLess(text.index("goto L0"), text.index("L1:"))

    def test_for_loop_without_condition_init_update(self):
        code = generate_tac("integer x = 0; for (; ; ) { x = x - 1; }")
        text = [i.format() for i in code]

        self.assertEqual(defined_labels(code), ["L0", "L1"])
        self.assertNotIn("ifFalse", "\n".join(text))
        self.assertIn("goto L0", text)
        self.assertLess(text.index("goto L0"), text.index("L1:"))

    def test_do_while_runs_body_before_condition(self):
        code = generate_tac("integer x = 5; do { x = x - 1; } while (x > 0);")
        text = [i.format() for i in code]

        self.assertEqual(defined_labels(code), ["L0"])
        self.assertEqual(jump_targets(code), ["L0"])
        self.assertLess(text.index("L0:"), text.index("x = t0"))
        self.assertLess(text.index("x = t0"), text.index("ifTrue t1 goto L0"))

    def test_nested_control_structures_have_unique_labels_and_valid_jumps(self):
        src = """
        integer total = 0;
        for (integer i = 4; i > 0; i = i - 1) {
            if (i > 2) {
                do {
                    total = total - 1;
                } while (total > 0);
            } else {
                total = total - i;
            }
        }
        """
        code = generate_tac(src)
        labels = defined_labels(code)
        targets = jump_targets(code)

        # Ensure control structures actually emitted labels and jumps
        self.assertGreaterEqual(len(labels), 5)
        self.assertGreaterEqual(len(targets), 4)
        # Every label is unique (no collisions)
        self.assertEqual(len(labels), len(set(labels)))
        # Every jump targets a defined label
        for target in targets:
            self.assertIn(target, labels)


if __name__ == "__main__":
    unittest.main()