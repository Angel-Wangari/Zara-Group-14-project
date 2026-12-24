
from typing import List

from src.lexer.tokens import TokenType
from src.parser.ast_nodes import FuncDecl, Param
from src.parser.expr_assign import ParseError


def parse_function(parser) -> FuncDecl:
    """Parse a function or method declaration."""

    parser.expect(TokenType.FUNC, "Expected 'func'")

    # Parse return type
    if parser.check(TokenType.VOID):
        return_type = parser.advance()
    else:
        return_type = parser.parse_type()

    # Parse function name
    name = parser.expect(
        TokenType.IDENTIFIER,
        "Expected function name"
    )

    # Opening parenthesis
    parser.expect(
        TokenType.LPAREN,
        "Expected '(' after function name"
    )

    params: List[Param] = []

    # Parse optional parameters
    if not parser.check(TokenType.RPAREN):
        while True:
            param_type = parser.parse_type()

            param_name = parser.expect(
                TokenType.IDENTIFIER,
                "Expected parameter name"
            )

            params.append(
                Param(
                    param_type=param_type,
                    name=param_name
                )
            )

            if not parser.match(TokenType.COMMA):
                break

            if parser.check(TokenType.RPAREN):
                raise ParseError(
                    "Expected parameter after ','",
                    parser.current()
                )

    # Closing parenthesis
    parser.expect(
        TokenType.RPAREN,
        "Expected ')' after function parameters"
    )

    # Function body
    body = parser.parse_block()

    return FuncDecl(
        return_type=return_type,
        name=name,
        params=params,
        body=body
    )
