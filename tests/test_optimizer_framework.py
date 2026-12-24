import unittest

from src.lexer.lexer import Lexer
from src.parser.recursive_descent import Parser
from src.ir.tac_generator import OperandKind, TACInstruction, TACOp, TACOperand
from src.ir.zara_tac_generator import ZaraTACGenerator
from src.optimizer.cfg import build_cfg
from src.optimizer.pass_manager import (
    DEFAULT_PASS_ORDER,
    OptimizationPass,
    OptimizerError,
    PassManager,
)
from src.optimizer.rewriter import (
    InstructionEditor,
    InvalidTACError,
    insert_instructions,
    remove_instructions,
    rewrite_instruction,
    validate_jumps,
)


def var(name):
    return TACOperand(OperandKind.VAR, name)


def const(value):
    return TACOperand(OperandKind.CONST, value)


def label(name):
    return TACOperand(OperandKind.LABEL, name)


def assign(name, value):
    return TACInstruction(TACOp.ASSIGN, result=var(name), arg1=const(value))


def lab(name):
    return TACInstruction(TACOp.LABEL, result=label(name))


def goto(name):
    return TACInstruction(TACOp.GOTO, result=label(name))


def if_false(name, condition="c"):
    return TACInstruction(TACOp.IF_FALSE, result=label(name), arg1=var(condition))


def lines(instructions):
    return [i.format() for i in instructions]


def tac_for(source):
    tree = Parser(Lexer(source).tokenize()).parse()
    generator = ZaraTACGenerator()
    generator.generate(tree)
    return generator.instructions


class TestRewriter(unittest.TestCase):

    def setUp(self):
        self.code = [assign("a", 1), assign("b", 2), assign("c", 3)]

    def test_rewrite_replaces_one_instruction(self):
        result = rewrite_instruction(self.code, 1, assign("b", 9))
        self.assertEqual(lines(result), ["a = 1", "b = 9", "c = 3"])

    def test_remove_several_instructions(self):
        self.assertEqual(lines(remove_instructions(self.code, [0, 2])), ["b = 2"])

    def test_insert_before_an_index(self):
        result = insert_instructions(self.code, 1, [assign("x", 7)])
        self.assertEqual(lines(result), ["a = 1", "x = 7", "b = 2", "c = 3"])

    def test_insert_at_the_end_appends(self):
        result = insert_instructions(self.code, 3, [assign("x", 7)])
        self.assertEqual(lines(result)[-1], "x = 7")

    def test_input_list_is_not_modified(self):
        original = list(self.code)
        remove_instructions(self.code, [0])
        rewrite_instruction(self.code, 0, assign("z", 0))
        self.assertEqual(self.code, original)

    def test_editor_indices_refer_to_the_original_list(self):
        editor = InstructionEditor(self.code)
        editor.remove(0).rewrite(2, assign("c", 30)).insert_after(1, [assign("n", 5)])
        self.assertEqual(lines(editor.apply()), ["b = 2", "n = 5", "c = 30"])

    def test_insert_before_and_after_the_same_instruction(self):
        editor = InstructionEditor(self.code)
        editor.insert_before(1, [assign("p", 1)]).insert_after(1, [assign("q", 2)])
        self.assertEqual(lines(editor.apply()), ["a = 1", "p = 1", "b = 2", "q = 2", "c = 3"])

    def test_insert_around_a_removed_instruction_keeps_the_inserts(self):
        editor = InstructionEditor(self.code)
        editor.remove(1).insert_before(1, [assign("p", 1)])
        self.assertEqual(lines(editor.apply()), ["a = 1", "p = 1", "c = 3"])

    def test_rewriting_and_removing_the_same_instruction_is_an_error(self):
        editor = InstructionEditor(self.code).rewrite(0, assign("z", 0))
        with self.assertRaises(InvalidTACError):
            editor.remove(0)

    def test_index_out_of_range(self):
        with self.assertRaises(IndexError):
            InstructionEditor(self.code).remove(5)

    def test_removing_a_label_that_is_still_jumped_to_is_rejected(self):
        code = [goto("L0"), assign("a", 1), lab("L0")]
        with self.assertRaisesRegex(InvalidTACError, "undefined label L0"):
            remove_instructions(code, [2])

    def test_removing_the_jump_and_its_label_together_is_allowed(self):
        code = [goto("L0"), assign("a", 1), lab("L0")]
        self.assertEqual(lines(remove_instructions(code, [0, 2])), ["a = 1"])

    def test_validate_reports_duplicate_labels(self):
        with self.assertRaisesRegex(InvalidTACError, "defined twice"):
            validate_jumps([lab("L0"), lab("L0")])

    def test_validate_accepts_real_tac(self):
        validate_jumps(tac_for("func void f() { for (int i = 0; i > 3; i = i - 1) { x = i; } }"))


class TestControlFlowGraph(unittest.TestCase):

    def test_straight_line_code_is_one_block(self):
        cfg = build_cfg([assign("a", 1), assign("b", 2)])
        self.assertEqual(len(cfg.blocks), 1)
        self.assertEqual(cfg.blocks[0].successors, [])

    def test_empty_program(self):
        cfg = build_cfg([])
        self.assertEqual(cfg.blocks, [])
        self.assertEqual(cfg.to_instructions(), [])

    def test_if_else_makes_a_diamond(self):
        code = [
            if_false("Lelse"), assign("a", 1), goto("Lend"),
            lab("Lelse"), assign("a", 2),
            lab("Lend"), assign("b", 3),
        ]
        cfg = build_cfg(code)
        self.assertEqual([b.start for b in cfg.blocks], [0, 1, 3, 5])
        self.assertEqual(cfg.blocks[0].successors, [2, 1])
        self.assertEqual(cfg.blocks[1].successors, [3])
        self.assertEqual(cfg.blocks[2].successors, [3])
        self.assertEqual(sorted(cfg.blocks[3].predecessors), [1, 2])

    def test_loop_has_a_back_edge(self):
        code = [lab("Ltop"), assign("a", 1), if_false("Lexit"), goto("Ltop"), lab("Lexit")]
        cfg = build_cfg(code)
        top = cfg.block_for_label("Ltop")
        body_jump = cfg.blocks[top.id + 1]
        self.assertIn(top.id, body_jump.successors)

    def test_goto_has_no_fall_through_edge(self):
        cfg = build_cfg([goto("L1"), assign("a", 1), lab("L1")])
        self.assertEqual(cfg.blocks[0].successors, [2])

    def test_code_after_goto_is_unreachable(self):
        cfg = build_cfg([goto("L1"), assign("a", 1), lab("L1")])
        self.assertEqual([b.id for b in cfg.unreachable_blocks()], [1])

    def test_block_lookup_helpers(self):
        cfg = build_cfg([if_false("L1"), assign("a", 1), lab("L1"), assign("b", 2)])
        self.assertEqual(cfg.block_for_label("L1").id, 2)
        self.assertIsNone(cfg.block_for_label("L9"))
        self.assertEqual(cfg.block_containing(1).id, 1)
        self.assertIsNone(cfg.block_containing(10))

    def test_to_instructions_round_trips(self):
        code = tac_for("func int f(int n) { if (n > 1) { n = 2; } else { n = 3; } return n; }")
        self.assertEqual(build_cfg(code).to_instructions(), code)

    def test_each_function_has_its_own_entry_block(self):
        code = tac_for("int g = 5; func void a() { x = 1; } func void b() { y = 2; }")
        cfg = build_cfg(code)
        self.assertEqual(len(cfg.entries), 3)
        first_ops = [cfg.blocks[i].instructions[0].op for i in cfg.entries]
        self.assertEqual(first_ops, [TACOp.ASSIGN, TACOp.FUNC_BEGIN, TACOp.FUNC_BEGIN])

    def test_control_does_not_fall_into_the_next_function(self):
        code = tac_for("func void a() { x = 1; } func void b() { y = 2; }")
        cfg = build_cfg(code)
        func_end_block = next(b for b in cfg.blocks if b.last.op == TACOp.FUNC_END)
        self.assertEqual(func_end_block.successors, [])

    def test_return_flows_to_the_function_exit(self):
        code = tac_for("func int f(int n) { if (n > 1) { return 1; } return 2; }")
        cfg = build_cfg(code)
        exit_block = next(b for b in cfg.blocks if b.last.op == TACOp.FUNC_END)
        return_blocks = [b for b in cfg.blocks if b.last.op == TACOp.RETURN]
        self.assertEqual(len(return_blocks), 2)
        for block in return_blocks:
            self.assertEqual(block.successors, [exit_block.id])
        self.assertEqual(cfg.unreachable_blocks(), [])

    def test_real_for_loop_has_a_back_edge_to_the_test(self):
        code = tac_for("func void f() { for (int i = 0; i > 3; i = i - 1) { x = i; } }")
        cfg = build_cfg(code)
        test_block = cfg.block_for_label("L0")
        back_edges = [b for b in cfg.blocks if test_block.id in b.successors and b.id > test_block.id]
        self.assertEqual(len(back_edges), 1)

    def test_format_lists_blocks_and_edges(self):
        text = build_cfg([if_false("L1"), assign("a", 1), lab("L1")]).format()
        self.assertIn("B0 [0:1] -> B2, B1", text)
        self.assertIn("B2 (L1)", text)


class AddOne(OptimizationPass):
    name = "add_one"

    def __init__(self, times):
        self.remaining = times

    def run(self, instructions):
        if self.remaining > 0:
            self.remaining -= 1
            return instructions + [assign("n", len(instructions))]
        return instructions


class Recorder(OptimizationPass):
    def __init__(self, name, log):
        self.name = name
        self.log = log

    def run(self, instructions):
        self.log.append(self.name)
        return instructions


class BreakLabels(OptimizationPass):
    name = "break_labels"

    def run(self, instructions):
        return [i for i in instructions if i.op != TACOp.LABEL]


class Mutator(OptimizationPass):
    name = "mutator"

    def run(self, instructions):
        instructions[0].result = var("hacked")
        return instructions


class TestPassManager(unittest.TestCase):

    def test_passes_run_in_the_given_order(self):
        log = []
        PassManager([Recorder("one", log), Recorder("two", log)]).run([assign("a", 1)])
        self.assertEqual(log[:2], ["one", "two"])

    def test_pipeline_repeats_until_nothing_changes(self):
        manager = PassManager([AddOne(3)])
        result = manager.run([assign("a", 1)])
        self.assertEqual(len(result.instructions), 4)
        self.assertEqual(result.iterations, 4)

    def test_stops_when_the_first_round_changes_nothing(self):
        result = PassManager([Recorder("only", [])]).run([assign("a", 1)])
        self.assertEqual(result.iterations, 1)

    def test_max_iterations_limits_the_rounds(self):
        result = PassManager([AddOne(100)], max_iterations=3).run([assign("a", 1)])
        self.assertEqual(result.iterations, 3)
        self.assertEqual(len(result.instructions), 4)

    def test_records_show_before_and_after_counts(self):
        result = PassManager([AddOne(1)]).run([assign("a", 1)])
        first = result.records[0]
        self.assertEqual((first.name, first.before, first.after, first.changed), ("add_one", 1, 2, True))
        self.assertFalse(result.records[-1].changed)
        self.assertIn("add_one", result.summary())

    def test_input_instructions_are_not_modified(self):
        code = [assign("a", 1)]
        PassManager([Mutator()]).run(code)
        self.assertEqual(code[0].result, var("a"))

    def test_a_pass_that_breaks_jumps_is_reported_by_name(self):
        code = [goto("L0"), lab("L0")]
        with self.assertRaisesRegex(OptimizerError, "break_labels"):
            PassManager([BreakLabels()]).run(code)

    def test_default_order_sorts_known_passes(self):
        log = []
        passes = [
            Recorder("loop_invariant_code_motion", log),
            Recorder("constant_folding", log),
            Recorder("custom", log),
            Recorder("dead_code_elimination", log),
        ]
        PassManager.with_default_order(passes).run([assign("a", 1)])
        self.assertEqual(
            log[:4],
            ["constant_folding", "dead_code_elimination", "loop_invariant_code_motion", "custom"],
        )

    def test_default_order_constant(self):
        self.assertEqual(
            DEFAULT_PASS_ORDER,
            ["constant_folding", "dead_code_elimination", "loop_invariant_code_motion"],
        )

    def test_add_pass(self):
        log = []
        manager = PassManager().add_pass(Recorder("late", log))
        manager.run([assign("a", 1)])
        self.assertEqual(log, ["late"])

    def test_works_on_real_tac(self):
        code = tac_for("func void f() { int x = 2 * 3; }")
        result = PassManager([Recorder("noop", [])]).run(code)
        self.assertEqual(lines(result.instructions), lines(code))


if __name__ == "__main__":
    unittest.main()