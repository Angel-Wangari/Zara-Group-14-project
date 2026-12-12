
import sys
from pathlib import Path

from src.lexer.lexer import Lexer, LexicalError
from src.errors.error_reporter import ErrorReporter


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
    else:
        print("\nLexical analysis completed.")


if __name__ == "__main__":
    main()
