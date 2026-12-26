import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.codegen.tac_codegen import TACCodeGenerator
from src.codegen.verifier import format_instruction_trace, verify_assembly
from src.errors.error_reporter import ErrorReporter
from src.ir.tac_printer import format_tac, print_tac
from src.ir.zara_tac_generator import ZaraTACGenerator
from src.lexer.lexer import Lexer, LexicalError
from src.oop.class_report import build_class_table, format_class_report
from src.optimizer.constant_folding import ConstantFoldingPass
from src.optimizer.dead_code import DeadCodeEliminationPass
from src.optimizer.loop_invariant import LoopInvariantCodeMotionPass
from src.optimizer.pass_manager import OptimizationResult, OptimizerError, PassManager
from src.parser.ast_printer import print_ast
from src.parser.recursive_descent import Parser
from src.parser.trace import TracingLRParser
from src.semantic.errors import SemanticError
from src.semantic.extended_analyzer import ExtendedSemanticAnalyzer
from src.translation.sdt import SDTTranslator
from src.translation.trace import TracingSDTTranslator

LINE = "-" * 65


def parse_top_down(tokens, reporter=None):
    parser = Parser(tokens, reporter=reporter)
    ast = parser.parse()
    return ast, list(parser.errors)


def parse_bottom_up(tokens, trace=False, reporter=None):
    from src.parser.bottom_up import LRParser, build_zara_rules, generate_slr_tables

    productions, action_table, goto_table, _ = generate_slr_tables(build_zara_rules())
    if trace:
        parser = TracingLRParser(productions, action_table, goto_table, reporter=reporter)
        ast, errors = parser.parse_with_recovery(tokens)
        print(parser.format_trace())
        print(LINE)
        return ast, errors
    return LRParser(
        productions, action_table, goto_table, reporter=reporter
    ).parse_with_recovery(tokens)


def run_semantic_analysis(ast, reporter):
    analyzer = ExtendedSemanticAnalyzer(reporter)
    try:
        analyzer.analyze(ast)
    except SemanticError:
        return False
    return not reporter.has_errors()


def optimize_tac(tac_instructions):
    """Run the default TAC optimization pipeline."""
    manager = PassManager.with_default_order([
        ConstantFoldingPass(),
        DeadCodeEliminationPass(),
        LoopInvariantCodeMotionPass(),
    ])
    return manager.run(tac_instructions)


def format_optimization_report(before_instructions, opt_result: OptimizationResult) -> str:
    """Build a before-vs-after comparison report for TAC optimization."""
    before_count = len(before_instructions)
    after_count = len(opt_result.instructions)
    removed = before_count - after_count
    pct = (removed / before_count * 100.0) if before_count else 0.0

    before_lines = format_tac(before_instructions).splitlines()
    after_lines = format_tac(opt_result.instructions).splitlines()
    left_width = max((len(line) for line in before_lines), default=20)
    left_width = max(left_width, len("BEFORE (Unoptimized)"))

    rows = [
        f"Instructions : {before_count} -> {after_count} (delta: {-removed:+d}, {pct:.1f}% reduction)",
        f"Iterations   : {opt_result.iterations}",
        "",
        f"{'BEFORE (Unoptimized)':<{left_width}} | AFTER (Optimized)",
        f"{'-' * left_width}-+-{'-' * 30}",
    ]
    total_rows = max(len(before_lines), len(after_lines))
    for i in range(total_rows):
        left = before_lines[i] if i < len(before_lines) else ""
        right = after_lines[i] if i < len(after_lines) else ""
        rows.append(f"{left:<{left_width}} | {right}")
    return "\n".join(rows)


def build_asm_summary(source: str, tac_instructions, asm_lines) -> str:
    """Format a compact summary pairing Zara source lines and target assembly."""
    src_lines = [line.strip() for line in source.splitlines() if line.strip()][:12]
    tac_lines = format_tac(tac_instructions).splitlines()[:12]
    asm_preview = [str(line) for line in asm_lines if str(line).strip()][:16]

    rows = ["Zara Source (preview):"]
    for line in src_lines:
        rows.append(f"  {line}")
    rows.append("\nFinal TAC (preview):")
    for line in tac_lines:
        rows.append(f"  {line}")
    rows.append("\nTarget Assembly (preview):")
    for line in asm_preview:
        rows.append(f"  {line}")
    if len(asm_lines) > len(asm_preview):
        rows.append(f"  ... ({len(asm_lines) - len(asm_preview)} more line(s))")
    return "\n".join(rows)


def build_arg_parser():
    cli = argparse.ArgumentParser(description="Zara compiler pipeline")
    cli.add_argument("source_file", help="path to a .zara file")
    cli.add_argument(
        "--parser", choices=["topdown", "bottomup"], default="topdown",
        help="which parser to use (default: topdown)",
    )
    cli.add_argument(
        "--trace", action="store_true",
        help="print the stack state at every step (bottom-up parser only)",
    )
    cli.add_argument(
        "--translation-trace", action="store_true",
        help="print synthesized place and code attributes for each AST node",
    )
    cli.add_argument(
        "--classes", action="store_true",
        help="print the class hierarchy, object layouts and method lookup table",
    )
    cli.add_argument("--tokens", action="store_true", help="also print the token table")
    cli.add_argument(
        "--print-assembly", "--assembly", action="store_true",
        help="print the complete generated assembly to stdout",
    )
    cli.add_argument(
        "--no-optimize", action="store_true",
        help="skip TAC optimization passes",
    )
    cli.add_argument(
        "--output-asm", type=Path, default=None,
        help="custom path for generated .asm output (default: <source>.asm)",
    )
    cli.add_argument(
        "--no-codegen", action="store_true",
        help="stop after TAC optimization without emitting .asm",
    )
    cli.add_argument(
        "--asm-trace", action="store_true",
        help="print a numbered trace of emitted target instructions",
    )
    return cli


def print_tokens(tokens, file_path):
    print(f"\nLexical analysis: {file_path}")
    print(LINE)
    print(f"{'TOKEN TYPE':<20} {'LEXEME':<20} {'LINE':<8} {'COLUMN'}")
    print(LINE)
    for token in tokens:
        if token.type.name != "EOF":
            print(f"{token.type.name:<20} {token.lexeme!r:<20} {token.line:<8} {token.column}")
    print(LINE)


def print_compilation_summary(error_count):
    status = "succeeded" if error_count == 0 else "failed"
    print(f"\nCompilation {status}: {error_count} error(s).")


def main(argv=None):
    args = build_arg_parser().parse_args(argv)
    file_path = Path(args.source_file)

    if not file_path.exists():
        print(f"Error: File '{file_path}' not found.")
        print_compilation_summary(1)
        return 1

    try:
        source = file_path.read_text(encoding="utf-8")
    except OSError as error:
        print(f"Error reading file: {error}")
        print_compilation_summary(1)
        return 1

    reporter = ErrorReporter()
    lexer = Lexer(source, reporter)

    try:
        tokens = lexer.tokenize()
    except LexicalError as error:
        reporter.lexical(str(error), lexer.line, lexer.column)
        tokens = []

    if args.tokens:
        print_tokens(tokens, file_path)

    if reporter.has_errors():
        print("\nLexical errors:")
        reporter.print_all()
        print_compilation_summary(reporter.error_count)
        return 1

    print("\nLexical analysis completed.")

    print(f"\nSyntax analysis (AST): {file_path}")
    print(LINE)
    if args.parser == "bottomup":
        ast, errors = parse_bottom_up(tokens, trace=args.trace, reporter=reporter)
    else:
        ast, errors = parse_top_down(tokens, reporter=reporter)

    if errors or reporter.has_errors():
        print("Syntax errors:")
        if reporter.has_errors():
            reporter.print_all()
        else:
            for error in errors:
                print(f"  {error}")
        print_compilation_summary(max(reporter.error_count, len(errors)))
        return 1

    if ast is None:
        print("Syntax analysis did not produce an AST.")
        print_compilation_summary(max(reporter.error_count, 1))
        return 1

    print_ast(ast)
    print(LINE)
    print("Syntax analysis completed.")

    print(f"\nSemantic analysis: {file_path}")
    print(LINE)
    if not run_semantic_analysis(ast, reporter):
        print("Semantic errors:")
        reporter.print_all()
        print_compilation_summary(max(reporter.error_count, 1))
        return 1
    print("Semantic analysis completed (0 errors).")

    class_table = build_class_table(ast)
    if args.classes:
        print(f"\nClass table: {file_path}")
        print(LINE)
        print(format_class_report(class_table))
        print(LINE)

    print(f"\nSyntax-directed translation: {file_path}")
    print(LINE)
    translator = TracingSDTTranslator() if args.translation_trace else SDTTranslator()
    translator.translate(ast)
    if args.translation_trace:
        print("Translation trace (post-order synthesized attributes):")
        print(translator.format_trace())
        print(LINE)
    code = translator.format_code()
    if code:
        print(code)
    print("Syntax-directed translation completed.")

    print(f"\nThree-Address Code (Unoptimized TAC): {file_path}")
    print(LINE)
    tac_generator = ZaraTACGenerator()
    tac_instructions = tac_generator.generate(ast)
    print_tac(tac_instructions)
    print("Unoptimized TAC generation completed.")

    final_tac = tac_instructions
    if not args.no_optimize:
        print(f"\nTAC Optimization Passes: {file_path}")
        print(LINE)
        try:
            opt_result = optimize_tac(tac_instructions)
        except OptimizerError as error:
            print(f"Optimization error: {error}")
            print_compilation_summary(reporter.error_count + 1)
            return 1
        print(opt_result.summary() or "(no passes run)")
        print(f"Completed in {opt_result.iterations} iteration(s).")

        print(f"\nThree-Address Code (Optimized TAC): {file_path}")
        print(LINE)
        print_tac(opt_result.instructions)
        print("Optimized TAC generation completed.")

        print(f"\nOptimization Comparison Report: {file_path}")
        print(LINE)
        print(format_optimization_report(tac_instructions, opt_result))
        final_tac = opt_result.instructions

    if not args.no_codegen:
        print(f"\nTarget Assembly Code Generation: {file_path}")
        print(LINE)
        codegen = TACCodeGenerator(class_table=class_table)
        try:
            asm_items = codegen.generate(final_tac)
        except (NotImplementedError, OSError, TypeError, ValueError) as error:
            print(f"Code generation error: {error}")
            print_compilation_summary(reporter.error_count + 1)
            return 1

        asm_text = "\n".join(str(item) for item in asm_items) + "\n"

        asm_path = args.output_asm if args.output_asm else file_path.with_suffix(".asm")
        try:
            asm_path.parent.mkdir(parents=True, exist_ok=True)
            asm_path.write_text(asm_text, encoding="utf-8")
        except OSError as error:
            print(f"Error writing assembly file '{asm_path}': {error}")
            print_compilation_summary(reporter.error_count + 1)
            return 1

        if args.print_assembly:
            print("\nGenerated Assembly:")
            print(LINE)
            print(asm_text, end="")
            print(LINE)

        print(build_asm_summary(source, final_tac, asm_items))
        print(f"\nSaved assembly to: {asm_path}")

        report = verify_assembly(asm_text)
        print(f"\n{report.format_report()}")
        if args.asm_trace:
            print(f"\nInstruction Trace ({asm_path}):")
            print(format_instruction_trace(asm_text))

        if not report.ok:
            print_compilation_summary(reporter.error_count + 1)
            return 1

    print_compilation_summary(reporter.error_count)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
