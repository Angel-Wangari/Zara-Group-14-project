
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from src.lexer.lexer import Lexer, LexicalError
from src.errors.error_reporter import ErrorReporter
from parser.recursive_descent import Parser
from parser.trace import TracingLRParser
from src.semantic.errors import SemanticError
from src.semantic.extended_analyzer import ExtendedSemanticAnalyzer
from src.translation.sdt import SDTTranslator
from src.translation.trace import TracingSDTTranslator
from src.ir.zara_tac_generator import ZaraTACGenerator
from src.oop.class_report import build_class_table, format_class_report
from src.ir.tac_printer import format_tac, print_tac
from src.optimizer.constant_folding import ConstantFoldingPass
from src.optimizer.dead_code import DeadCodeEliminationPass
from src.optimizer.loop_invariant import LoopInvariantCodeMotionPass
from src.optimizer.pass_manager import OptimizationResult, OptimizerError, PassManager

LINE = "-" * 65


def parse_top_down(tokens):
    parser = Parser(tokens)
    ast = parser.parse()
    return ast, list(parser.errors)


def parse_bottom_up(tokens, trace=False):
    productions, action_table, goto_table, _ = generate_slr_tables(build_zara_rules())
    if trace:
        parser = TracingLRParser(productions, action_table, goto_table)
        try:
            ast = parser.parse(tokens)
            errors = []
        except Exception as error:
            ast, errors = None, [error]
        print(parser.format_trace())
        print(LINE)
        return ast, errors
    return LRParser(productions, action_table, goto_table).parse_with_recovery(tokens)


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


def build_arg_parser():
    cli = argparse.ArgumentParser(description="Zara compiler front end")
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
        "--no-optimize", action="store_true",
        help="skip TAC optimization passes",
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


def main():
    if len(sys.argv) < 2:
        print("Usage: python -m src.main <source_file>")
        return

    file_path = Path(sys.argv[1])

    if not file_path.exists():
        print(f"Error: File '{file_path}' not found.")
        return

    try:
        source = file_path.read_text(encoding="utf-8")
    except OSError as error:
        print(f"Error reading file: {error}")
        return

    reporter = ErrorReporter()
    lexer = Lexer(source, reporter)

    print(f"\nLexical analysis: {file_path}")
    print("-" * 65)
    print(f"{'TOKEN TYPE':<20} {'LEXEME':<20} {'LINE':<8} {'COLUMN'}")
    print("-" * 65)

    tokens = []
    try:
        tokens = lexer.tokenize()

        for token in tokens:
            if token.type.name == "EOF":
                continue

            print(
                f"{token.type.name:<20} "
                f"{token.lexeme!r:<20} "
                f"{token.line:<8} "
                f"{token.column}"
            )

    except LexicalError as error:
        reporter.lexical(str(error), lexer.line, lexer.column)

    print("-" * 65)

    if reporter.has_errors():
        print("\nLexical errors:")
        reporter.print_all()
        
        return

    print("\nLexical analysis completed.")

    # Feed lexer output directly into the parser
    print(f"\nSyntax analysis (AST): {file_path}")
    print("-" * 65)
    parser = Parser(tokens)
    ast = parser.parse()

    if parser.errors:
        print("Syntax erroors:")
        for err in parser.errors:
            print(f"  {err}")
    else:
        ast, errors = parse_top_down(tokens)

    if errors:
        print("Syntax errors:")
        for error in errors:
            print(f"  {error}")
        return 1

    print_ast(ast)
    print(LINE)
    print("Syntax analysis completed.")

    print(f"\nSemantic analysis: {file_path}")
    print(LINE)
    if not run_semantic_analysis(ast, reporter):
        print("Semantic errors:")
        reporter.print_all()
        return 1
    print("Semantic analysis completed (0 errors).")

    if args.classes:
        print(f"\nClass table: {file_path}")
        print(LINE)
        print(format_class_report(build_class_table(ast)))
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

    if not args.no_optimize:
        print(f"\nTAC Optimization Passes: {file_path}")
        print(LINE)
        try:
            opt_result = optimize_tac(tac_instructions)
        except OptimizerError as error:
            print(f"Optimization error: {error}")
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
    return 0


if __name__ == "__main__":
    main()
