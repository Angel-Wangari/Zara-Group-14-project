from typing import List, Optional, Union

from src.lexer.tokens import Token, TokenType
try:
    from src.errors.compiler_error import CompilerError, ErrorPhase
except ImportError:
    from errors.compiler_error import CompilerError, ErrorPhase
from src.parser.ast_nodes import (
    AssignStmt,
    BinaryExpr,
    IndexExpr,
    LiteralExpr,
    Node,
    UnaryExpr,
    VariableExpr,
)


class ParseError(CompilerError):
    """Syntax error raised by the top-down recursive descent parser."""

    def __init__(self, message: str, token: Optional[Token] = None):
        self.token = token
        line = token.line if token is not None else 0
        column = token.column if token is not None else None
        super().__init__(
            phase=ErrorPhase.SYNTAX,
            message=message,
            line=line,
            column=column,
        )

    def __str__(self) -> str:
        location = f"line {self.line}"
        if self.column is not None:
            location += f", column {self.column}"
        return f"syntax error [{type(self).__name__}] at {location}: {self.message}"


Expr = Node

class ExprAssignParser:
    """Recursive descent parser for Zara expressions, relational checks, and assignments."""

    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0

    def current(self) -> Token:
        if self.pos >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[self.pos]

    def match(self, *types: TokenType) -> Optional[Token]:
        tok = self.current()
        if tok.type in types:
            self.pos += 1
            return tok
        return None

    def expect(self, token_type: TokenType, message: str) -> Token:
        tok = self.current()
        if tok.type == token_type:
            self.pos += 1
            return tok
        raise ParseError(message, tok)

    def parse_assignment(self, consume_semicolon: bool = True) -> AssignStmt:
        ident_tok = self.expect(
            TokenType.IDENTIFIER,
            "Expected variable name on left-hand side of assignment",
        )
        target: Union[VariableExpr, IndexExpr] = VariableExpr(
            name=ident_tok.lexeme, token=ident_tok
        )

        while self.match(TokenType.LBRACKET):
            index_expr = self.parse_expression()
            self.expect(TokenType.RBRACKET, "Expected ']' after array index")
            target = IndexExpr(target=target, index=index_expr, token=ident_tok)

        assign_tok = self.expect(TokenType.ASSIGN, "Expected '=' in assignment")
        value_expr = self.parse_expression()

        if consume_semicolon:
            self.expect(TokenType.SEMICOLON, "Expected ';' after assignment")

        return AssignStmt(target=target, value=value_expr, token=assign_tok)

    def parse_expression(self) -> Expr:
        return self.parse_logic()

    def parse_logic(self) -> Expr:
        return self.parse_relational()

    def parse_relational(self) -> Expr:
        expr = self.parse_additive()
        while True:
            op = self.match(TokenType.EQUAL_EQUAL, TokenType.GREATER)
            if not op:
                break
            right = self.parse_additive()
            expr = BinaryExpr(left=expr, operator=op, right=right)
        return expr

    def parse_additive(self) -> Expr:
        expr = self.parse_multiplicative()
        while True:
            op = self.match(TokenType.MINUS)
            if not op:
                break
            right = self.parse_multiplicative()
            expr = BinaryExpr(left=expr, operator=op, right=right)
        return expr

    def parse_multiplicative(self) -> Expr:
        expr = self.parse_unary()
        while True:
            op = self.match(TokenType.STAR, TokenType.SLASH)
            if not op:
                break
            right = self.parse_unary()
            expr = BinaryExpr(left=expr, operator=op, right=right)
        return expr

    def parse_unary(self) -> Expr:
        op = self.match(TokenType.MINUS)
        if op:
            operand = self.parse_unary()
            return UnaryExpr(operator=op, operand=operand)
        return self.parse_primary()

    def parse_primary(self) -> Expr:
        tok = self.current()

        if tok.type == TokenType.INT_LIT:
            self.pos += 1
            return LiteralExpr(value=int(tok.lexeme), token=tok)

        if tok.type == TokenType.FLOAT_LIT:
            self.pos += 1
            return LiteralExpr(value=float(tok.lexeme), token=tok)

        if tok.type == TokenType.STRING_LIT:
            self.pos += 1
            return LiteralExpr(value=tok.lexeme[1:-1], token=tok)

        if tok.type == TokenType.IDENTIFIER:
            self.pos += 1
            expr: Expr = VariableExpr(name=tok.lexeme, token=tok)
            while self.match(TokenType.LBRACKET):
                idx = self.parse_expression()
                self.expect(TokenType.RBRACKET, "Expected ']' after index expression")
                expr = IndexExpr(target=expr, index=idx, token=tok)
            return expr

        if tok.type == TokenType.LPAREN:
            self.pos += 1
            inner = self.parse_expression()
            self.expect(TokenType.RPAREN, "Expected ')' after parenthesized expression")
            return inner

        raise ParseError(
            f"Unexpected token {tok.type.name} ({tok.lexeme!r}) in expression", tok
        )
