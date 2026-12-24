from src.errors.compiler_error import CompilerError, ErrorPhase

try:
    from .identifiers import match_identifier
    from .literals import match_number, match_string
    from .tokens import Token, TokenType
except ImportError:
    from identifiers import match_identifier
    from literals import match_number, match_string
    from tokens import Token, TokenType


class LexicalError(CompilerError):
    """An error detected during lexical analysis."""

    def __init__(self, message, line, column):
        super().__init__(
            phase=ErrorPhase.LEXICAL,
            message=message,
            line=line,
            column=column,
        )


class Lexer:
    def __init__(self, source: str, reporter=None):
        self.source = source
        self.position = 0
        self.line = 1
        self.column = 1
        self.reporter = reporter

    def current_character(self):
        if self.position >= len(self.source):
            return None
        return self.source[self.position]

    def advance(self):
        character = self.current_character()

        if character is None:
            return None

        self.position += 1

        if character == "\n":
            self.line += 1
            self.column = 1
        else:
            self.column += 1

        return character

    def peek(self, offset=1):
        position = self.position + offset

        if position >= len(self.source):
            return None

        return self.source[position]

    def _report_or_raise(self, error):
        if self.reporter is None:
            raise error

        self.reporter.add_error(error)

    def getNextToken(self):
        """Return the next token, skipping whitespace and comments."""

        while self.current_character() is not None:
            token = self._next_token()

            if token is not None:
                return token

        return Token(TokenType.EOF, "", self.line, self.column)

    def tokenize(self):
        """Tokenize the entire source and collect recoverable lexical errors."""

        tokens = []

        while self.current_character() is not None:
            try:
                token = self._next_token()

                if token is not None:
                    tokens.append(token)

            except LexicalError as error:
                self._report_or_raise(error)

                # The malformed construct has already been consumed.
                # Continue scanning instead of stopping at the first error.
                continue

        tokens.append(Token(TokenType.EOF, "", self.line, self.column))
        return tokens

    def scan(self):
        return self.tokenize()

    lex = tokenize

    def _next_token(self):
        current = self.current_character()

        if current in (" ", "\t", "\r", "\n"):
            self.advance()
            return None

        # Line comments
        if current == "/" and self.peek() == "/":
            self._skip_line_comment()
            return None

        if current == "#":
            self._skip_line_comment()
            return None

        # Block comments
        if current == "/" and self.peek() == "*":
            self._skip_block_comment()
            return None

        line = self.line
        column = self.column

        if current == '"':
            return self._read_string(line, column)

        if current.isalpha() or current == "_":
            return self._read_identifier(line, column)

        if current.isdigit():
            return self._read_number(line, column)

        single_character_tokens = {
            "=": TokenType.ASSIGN,
            "*": TokenType.STAR,
            "/": TokenType.SLASH,
            "-": TokenType.MINUS,
            ">": TokenType.GREATER,
            ";": TokenType.SEMICOLON,
            ",": TokenType.COMMA,
            ".": TokenType.DOT,
            "(": TokenType.LPAREN,
            ")": TokenType.RPAREN,
            "{": TokenType.LBRACE,
            "}": TokenType.RBRACE,
            "[": TokenType.LBRACKET,
            "]": TokenType.RBRACKET,
        }

        # Equality operator
        if current == "=" and self.peek() == "=":
            self.advance()
            self.advance()
            return Token(TokenType.EQUAL_EQUAL, "==", line, column)

        if current in single_character_tokens:
            self.advance()
            return Token(
                single_character_tokens[current],
                current,
                line,
                column,
            )

        # Illegal character: report it and skip it.
        invalid = self.advance()

        error = LexicalError(
            f"Illegal character {invalid!r}",
            line,
            column,
        )

        if self.reporter is None:
            # Preserve the INVALID token behaviour for callers without a reporter.
            return Token(TokenType.INVALID, invalid, line, column)

        self.reporter.add_error(error)
        return Token(TokenType.INVALID, invalid, line, column)

    def _skip_line_comment(self):
        while self.current_character() is not None:
            if self.current_character() == "\n":
                break
            self.advance()

    def _skip_block_comment(self):
        start_line = self.line
        start_column = self.column

        self.advance()
        self.advance()

        while self.current_character() is not None:
            if self.current_character() == "*" and self.peek() == "/":
                self.advance()
                self.advance()
                return

            self.advance()

        raise LexicalError(
            "Unterminated block comment",
            start_line,
            start_column,
        )

    def _advance_by(self, count):
        for _ in range(count):
            self.advance()

    def _read_string(self, line, column):
        lexeme = match_string(self.source, self.position)

        if lexeme is None:
            # Skip the malformed string up to the newline or EOF.
            # This allows the lexer to continue on the next line.
            while self.current_character() is not None:
                if self.current_character() == "\n":
                    break
                self.advance()

            raise LexicalError(
                "Unterminated string literal",
                line,
                column,
            )

        self._advance_by(len(lexeme))

        return Token(
            TokenType.STRING_LIT,
            lexeme,
            line,
            column,
        )

    def _read_identifier(self, line, column):
        token_type, lexeme = match_identifier(
            self.source,
            self.position,
        )

        self._advance_by(len(lexeme))

        return Token(token_type, lexeme, line, column)

    def _read_number(self, line, column):
        token_type, lexeme, is_valid = match_number(
            self.source,
            self.position,
        )

        self._advance_by(len(lexeme))

        if not is_valid:
            error = LexicalError(
                f"Malformed number literal {lexeme!r}",
                line,
                column,
            )

            if self.reporter is None:
                return Token(TokenType.INVALID, lexeme, line, column)

            self.reporter.add_error(error)

        return Token(token_type, lexeme, line, column)