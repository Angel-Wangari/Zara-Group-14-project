import argparse
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
ROOT_DIR = SRC_DIR.parent
for path in (str(ROOT_DIR), str(SRC_DIR)):
    if path not in sys.path:
        sys.path.insert(0, path)

# Import everything through the same root (src on sys.path) so the lexer
# and both parsers share one TokenType enum
from lexer.lexer import Lexer, LexicalError
from errors.error_reporter import ErrorReporter
from parser.ast_printer import print_ast
from parser.bottom_up import LRParser, build_zara_rules, generate_slr_tables
from parser.recursive_descent import Parser
from parser.trace import TracingLRParser
from src.semantic.errors import SemanticError
from src.semantic.extended_analyzer import ExtendedSemanticAnalyzer
from src.translation.sdt import SDTTranslator
from src.translation.trace import TracingSDTTranslator
from src.ir.zara_tac_generator import ZaraTACGenerator
from src.ir.tac_printer import print_tac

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
    cli.add_argument("--tokens", action="store_true", help="also print the token table")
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
    args = build_arg_parser().parse_args()
    file_path = Path(args.source_file)

    if not file_path.exists():
        print(f"Error: File '{file_path}' not found.")
        return 1
    if args.trace and args.parser != "bottomup":
        print("Note: --trace only applies to --parser bottomup; ignoring it.")

    try:
        source = file_path.read_text(encoding="utf-8")
    except OSError as error:
        print(f"Error reading file: {error}")
        return 1

    reporter = ErrorReporter()
    lexer = Lexer(source, reporter)
    tokens = []
    try:
        tokens = lexer.tokenize()
    except LexicalError as error:
        reporter.lexical(str(error), lexer.line, lexer.column)

    if args.tokens:
        print_tokens(tokens, file_path)

    if reporter.has_errors():
        print("\nLexical errors:")
        reporter.print_all()
        return 1
    print("\nLexical analysis completed.")

    name = "bottom-up (SLR)" if args.parser == "bottomup" else "top-down (recursive descent)"
    print(f"\nSyntax analysis, {name}: {file_path}")
    print(LINE)

    if args.parser == "bottomup":
        ast, errors = parse_bottom_up(tokens, trace=args.trace)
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

    print(f"\nThree-Address Code (TAC): {file_path}")
    print(LINE)
    tac_generator = ZaraTACGenerator()
    tac_instructions = tac_generator.generate(ast)
    print_tac(tac_instructions)
    print("TAC generation completed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
