# TODO: lexer.py

try:
    from .identifiers import match_identifier
    from .literals import match_number, match_string
    from .tokens import Token, TokenType
except ImportError:
    from identifiers import match_identifier
    from literals import match_number, match_string
    from tokens import Token, TokenType


class LexicalError(Exception):
    """Raised for unterminated strings or block comments."""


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

    def peek(self, offset: int = 1):
        position = self.position + offset
        if position >= len(self.source):
            return None
        return self.source[position]

    def getNextToken(self) -> Token:
        """Return the next non-whitespace/non-comment Token, or EOF."""
        while self.current_character() is not None:
            token = self._next_token()
            if token is not None:
                return token
        return Token(TokenType.EOF, "", self.line, self.column)

    def tokenize(self) -> list[Token]:
        tokens = []
        while self.current_character() is not None:
            try:
                token = self._next_token()
            except LexicalError as error:
                if self.reporter is None:
                    raise

                try:
                    from src.errors.error_reporter import ErrorPhase
                    self.reporter.report(
                        ErrorPhase.LEXICAL,
                        str(error),
                        self.line,
                        self.column,
                    )
                except ImportError:
                    pass

                # Move beyond the malformed construct instead of looping forever.
                if self.position < len(self.source):
                    self.advance()
                break

            if token is not None:
                tokens.append(token)

        tokens.append(Token(TokenType.EOF, "", self.line, self.column))
        return tokens

    def scan(self) -> list[Token]:
        return self.tokenize()

    lex = tokenize

    def _next_token(self):
        current = self.current_character()

        # Ignore whitespace while retaining the source line number.
        if current in (" ", "\t", "\r", "\n"):
            self.advance()
            return None

        # // begins a line comment.
        if current == "/" and self.peek() == "/":
            self._skip_line_comment()
            return None

        # # also begins a line comment for concise Zara comments.
        if current == "#":
            self._skip_line_comment()
            return None

        # /* ... */ begins a block comment, possibly across lines.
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

        if current in ("=", "!") and self.peek() == "=":
            self.advance()
            self.advance()
            return Token(TokenType.EQUAL_EQUAL, "==", line, column)

        if current in single_character_tokens:
            self.advance()
            return Token(single_character_tokens[current], current, line, column)

        invalid = self.advance()
        if self.reporter is not None:
            try:
                from src.errors.error_reporter import ErrorPhase
                self.reporter.report(
                    ErrorPhase.LEXICAL,
                    f"Invalid character {invalid!r}",
                    line,
                    column,
                )
            except ImportError:
                pass
        return Token(TokenType.INVALID, invalid, line, column)

    def _skip_line_comment(self):
        while self.current_character() is not None:
            if self.current_character() == "\n":
                break
            self.advance()

    def _skip_block_comment(self):
        start_line = self.line
        start_column = self.column

        # Consume opening /*.
        self.advance()
        self.advance()

        while self.current_character() is not None:
            if self.current_character() == "*" and self.peek() == "/":
                self.advance()
                self.advance()
                return
            self.advance()

        raise LexicalError(
            f"Unterminated block comment starting at line {start_line}, column {start_column}"
        )

    def _advance_by(self, count: int):
        for _ in range(count):
            self.advance()

    def _read_string(self, line: int, column: int):
        lexeme = match_string(self.source, self.position)
        if lexeme is None:
            raise LexicalError(
                f"Unterminated string literal at line {line}, column {column}"
            )
        self._advance_by(len(lexeme))
        return Token(TokenType.STRING_LIT, lexeme, line, column)

    def _read_identifier(self, line: int, column: int):
        matched = match_identifier(self.source, self.position)
        token_type, lexeme = matched
        self._advance_by(len(lexeme))
        return Token(token_type, lexeme, line, column)

    def _read_number(self, line: int, column: int):
        matched = match_number(self.source, self.position)
        token_type, lexeme, is_valid = matched
        self._advance_by(len(lexeme))
        if not is_valid and self.reporter is not None:
            try:
                from src.errors.error_reporter import ErrorPhase
                self.reporter.report(
                    ErrorPhase.LEXICAL,
                    f"Malformed number literal {lexeme!r}",
                    line,
                    column,
                )
            except ImportError:
                pass
        return Token(token_type, lexeme, line, column)
