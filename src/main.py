
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from src.lexer.lexer import Lexer, LexicalError
from src.errors.error_reporter import ErrorReporter
from parser.recursive_descent import Parser
from parser.ast_printer import print_ast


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
        print_ast(ast)
        print("-" * 65)
        print("Syntax analysis completed.")


if __name__ == "__main__":
    main()
