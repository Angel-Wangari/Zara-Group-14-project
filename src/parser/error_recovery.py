
from src.lexer.tokens import TokenType


class PanicModeRecovery:
    """Panic-mode helpers for parser error recovery."""

    STATEMENT_STARTS = {
        TokenType.INT,
        TokenType.INTEGER,
        TokenType.FLOAT,
        TokenType.STRING,
        TokenType.ARRAY,
        TokenType.STACK,
        TokenType.IF,
        TokenType.DO,
        TokenType.FOR,
        TokenType.RETURN,
        TokenType.LBRACE,
        TokenType.IDENTIFIER,
    }

    DECLARATION_STARTS = {
        TokenType.FUNC,
        TokenType.CLASS,
        TokenType.INT,
        TokenType.INTEGER,
        TokenType.FLOAT,
        TokenType.STRING,
        TokenType.ARRAY,
        TokenType.STACK,
    }

    def synchronize(self, tokens, position: int) -> int:
        """Recover after an error at program level."""

        while position < len(tokens):
            token = tokens[position]

            if token.type == TokenType.EOF:
                return position

            if token.type == TokenType.SEMICOLON:
                return position + 1

            if token.type in self.DECLARATION_STARTS:
                return position

            # Class-typed variable declaration: ClassName variableName
            if (
                token.type == TokenType.IDENTIFIER
                and position + 1 < len(tokens)
                and tokens[position + 1].type == TokenType.IDENTIFIER
            ):
                return position

            position += 1

        return position

    def recover_statement(self, tokens, position: int) -> int:
        """Recover after an error inside a block."""

        while position < len(tokens):
            token = tokens[position]

            if token.type in (TokenType.EOF, TokenType.RBRACE):
                return position

            if token.type == TokenType.SEMICOLON:
                return position + 1

            if token.type in self.STATEMENT_STARTS:
                return position

            position += 1

        return position

    def recover_header(self, tokens, position: int) -> int:
        """Recover from a malformed control-flow header (`if`, `for`, `do-while`).

        Stops at `{` so the body block can still be parsed, or at `;`, `}`,
        `EOF`, or the start of the next statement.
        """
        while position < len(tokens):
            token = tokens[position]

            if token.type in (
                TokenType.EOF,
                TokenType.RBRACE,
                TokenType.LBRACE,
            ):
                return position

            if token.type == TokenType.RPAREN:
                return position + 1

            if token.type == TokenType.SEMICOLON:
                return position + 1

            if token.type in self.STATEMENT_STARTS:
                return position

            position += 1

        return position

    def skip_invalid_token(self, tokens, position: int) -> int:
        """Skip one token to guarantee forward progress."""

        if position < len(tokens):
            return position + 1

        return position
