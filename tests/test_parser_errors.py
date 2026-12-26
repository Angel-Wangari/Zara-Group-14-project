
from src.lexer.lexer import Lexer
from src.parser.recursive_descent import Parser


def parse_source(source):
    """Tokenize and parse a Zara source program."""
    tokens = Lexer(source).tokenize()
    parser = Parser(tokens)
    program = parser.parse()
    return program, parser


def test_invalid_function_header_reports_error():
    source = """
    func int (int a) {
        return a;
    }
    """

    program, parser = parse_source(source)

    assert len(parser.errors) > 0


def test_parser_recovers_after_invalid_statement():
    source = """
    func void broken() {
        int number = ;
    }

    func void good() {
        return;
    }
    """

    program, parser = parse_source(source)

    # The malformed statement should produce a parser error.
    assert len(parser.errors) > 0

    # The parser should continue and recognise the valid function.
    assert any(
        declaration.name.lexeme == "good"
        for declaration in program.declarations
        if hasattr(declaration, "name")
    )


def test_missing_semicolon_reports_error():
    source = """
    func void main() {
        int number = 10
        return;
    }
    """

    program, parser = parse_source(source)

    assert len(parser.errors) > 0


def test_valid_function_has_no_parser_errors():
    source = """
    func int calculate(int a, int b) {
        return a - b;
    }
    """

    program, parser = parse_source(source)

    assert len(parser.errors) == 0
    assert len(program.declarations) == 1
