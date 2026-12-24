import unittest
from pathlib import Path

from src.errors.error_reporter import ErrorReporter
from src.lexer.lexer import Lexer
from src.parser.recursive_descent import Parser
from src.ir.tac_generator import OperandKind, TACInstruction, TACOp
from src.ir.zara_tac_generator import ZaraTACGenerator
from src.main import format_optimization_report, optimize_tac
from src.semantic.extended_analyzer import ExtendedSemanticAnalyzer


def compile_zara_to_tac(source: str):
    reporter = ErrorReporter()
    tokens = Lexer(source, reporter).tokenize()
    assert not reporter.has_errors(), f"Lexical errors: {reporter.errors}"
    parser = Parser(tokens)
    ast = parser.parse()
    assert not parser.errors, f"Syntax errors: {parser.errors}"
    analyzer = ExtendedSemanticAnalyzer(reporter)
    analyzer.analyze(ast)
    assert not reporter.has_errors(), f"Semantic errors: {reporter.errors}"
    return ZaraTACGenerator().generate(ast)


def _eval_operand(operand, env):
    if operand is None:
        return None
    if operand.kind == OperandKind.CONST:
        return operand.value
    if operand.kind in (OperandKind.VAR, OperandKind.TEMP):
        return env.get(operand.value, 0)
    return operand.value


def execute_tac_function(instructions, func_name: str, args=None):
    """Minimal TAC interpreter for verifying program semantics."""
    args = list(args or [])
    func_blocks = {}
    current_func = None
    for instr in instructions:
        if instr.op == TACOp.FUNC_BEGIN:
            current_func = instr.arg1.value
            func_blocks[current_func] = []
        elif instr.op == TACOp.FUNC_END:
            current_func = None
        elif current_func is not None:
            func_blocks[current_func].append(instr)

    body = func_blocks[func_name]
    labels = {
        instr.result.value: idx
        for idx, instr in enumerate(body)
        if instr.op == TACOp.LABEL
    }

    env = {}
    arg_idx = 0
    call_params = []
    pc = 0
    while pc < len(body):
        instr = body[pc]
        op = instr.op
        if op == TACOp.PARAM_DECL:
            env[instr.result.value] = args[arg_idx]
            arg_idx += 1
        elif op == TACOp.ASSIGN:
            env[instr.result.value] = _eval_operand(instr.arg1, env)
        elif op in (TACOp.ADD, TACOp.SUB, TACOp.MUL, TACOp.DIV, TACOp.GT, TACOp.LT, TACOp.EQ):
            a = _eval_operand(instr.arg1, env)
            b = _eval_operand(instr.arg2, env)
            ops = {
                TACOp.ADD: lambda x, y: x + y,
                TACOp.SUB: lambda x, y: x - y,
                TACOp.MUL: lambda x, y: x * y,
                TACOp.DIV: lambda x, y: x // y if isinstance(x, int) and isinstance(y, int) else x / y,
                TACOp.GT: lambda x, y: x > y,
                TACOp.LT: lambda x, y: x < y,
                TACOp.EQ: lambda x, y: x == y,
            }
            env[instr.result.value] = ops[op](a, b)
        elif op == TACOp.GOTO:
            pc = labels[instr.result.value]
            continue
        elif op == TACOp.IF_FALSE:
            if not _eval_operand(instr.arg1, env):
                pc = labels[instr.result.value]
                continue
        elif op == TACOp.IF_TRUE:
            if _eval_operand(instr.arg1, env):
                pc = labels[instr.result.value]
                continue
        elif op == TACOp.PARAM:
            call_params.append(_eval_operand(instr.arg1, env))
        elif op == TACOp.CALL:
            callee = instr.arg1.value
            argc = instr.arg2.value
            callee_args = call_params[-argc:] if argc else []
            call_params = call_params[:-argc] if argc else call_params
            ret = execute_tac_function(instructions, callee, callee_args)
            if instr.result is not None:
                env[instr.result.value] = ret
        elif op == TACOp.RETURN:
            return _eval_operand(instr.arg1, env)
        pc += 1
    return None


class TestWeek08Optimization(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sample_path = Path(__file__).resolve().parent.parent / "samples" / "valid" / "week08_optimizations.zara"
        cls.source = sample_path.read_text(encoding="utf-8")
        cls.unoptimized = compile_zara_to_tac(cls.source)
        cls.result = optimize_tac(cls.unoptimized)
        cls.optimized = cls.result.instructions

    def test_constant_folded_values_are_exact(self):
        # constant_folding_demo: (20 - 3 * 4) - (10 - 4) * 2 = 8 - 12 = -4
        returns = [i for i in self.optimized if i.op == TACOp.RETURN]
        self.assertTrue(
            any(i.arg1 is not None and i.arg1.kind == OperandKind.CONST and i.arg1.value == -4 for i in returns),
            "Expected constant_folding_demo to fold to 'return -4'",
        )
        self.assertEqual(execute_tac_function(self.optimized, "constant_folding_demo"), -4)

    def test_dead_instructions_removed_while_side_effects_remain(self):
        source = """
        func int helper(int x) {
            return x * 2;
        }
        func int dce_with_call(int n) {
            int unused_pure = n * 10 - 5;
            int unused_call = helper(n);
            return n - 1;
        }
        """
        unopt = compile_zara_to_tac(source)
        opt = optimize_tac(unopt).instructions

        # Pure unused calculation should be removed
        self.assertFalse(any(i.result and i.result.value == "unused_pure" for i in opt))
        # Side-effecting call must remain
        self.assertTrue(any(i.op == TACOp.CALL and i.arg1.value == "helper" for i in opt))

    def test_loop_invariant_hoisted_not_duplicated(self):
        # In licm_demo, a * b is loop-invariant and should be hoisted to LICM_PREHEADER_0
        mul_instrs = [i for i in self.optimized if i.op == TACOp.MUL]
        self.assertEqual(len(mul_instrs), 1, "Expected a * b to appear once (hoisted, not duplicated)")

        preheader_idx = next(
            idx for idx, i in enumerate(self.optimized)
            if i.op == TACOp.LABEL and "LICM_PREHEADER" in i.result.value
        )
        loop_header_idx = next(
            idx for idx, i in enumerate(self.optimized)
            if i.op == TACOp.LABEL and i.result.value == "L0"
        )
        mul_idx = next(idx for idx, i in enumerate(self.optimized) if i.op == TACOp.MUL)
        self.assertLess(preheader_idx, mul_idx)
        self.assertLess(mul_idx, loop_header_idx)

    def test_program_semantics_unchanged(self):
        self.assertEqual(
            execute_tac_function(self.unoptimized, "constant_folding_demo"),
            execute_tac_function(self.optimized, "constant_folding_demo"),
        )
        for n in (0, 5, 12):
            self.assertEqual(
                execute_tac_function(self.unoptimized, "dead_code_demo", [n]),
                execute_tac_function(self.optimized, "dead_code_demo", [n]),
            )
        for a, b, limit in ((3, 4, 5), (2, 7, 0), (1, 9, 3)):
            self.assertEqual(
                execute_tac_function(self.unoptimized, "licm_demo", [a, b, limit]),
                execute_tac_function(self.optimized, "licm_demo", [a, b, limit]),
            )

    def test_comparison_report_format(self):
        report = format_optimization_report(self.unoptimized, self.result)
        self.assertIn("BEFORE (Unoptimized)", report)
        self.assertIn("AFTER (Optimized)", report)
        self.assertIn("Instructions :", report)


if __name__ == "__main__":
    unittest.main()
