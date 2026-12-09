# TODO: lexer.py

try:
    from .tokens import KEYWORDS, Token, TokenType
except ImportError:
    from tokens import KEYWORDS, Token, TokenType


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

    def _read_string(self, line: int, column: int):
        start = self.position
        self.advance()  # Opening quote

        while self.current_character() is not None:
            if self.current_character() == "\\":
                self.advance()
                if self.current_character() is not None:
                    self.advance()
                continue

            if self.current_character() == '"':
                self.advance()
                lexeme = self.source[start:self.position]
                return Token(TokenType.STRING_LIT, lexeme, line, column)

            if self.current_character() == "\n":
                raise LexicalError(
                    f"Unterminated string literal at line {line}, column {column}"
                )

            self.advance()

        raise LexicalError(
            f"Unterminated string literal at line {line}, column {column}"
        )

    def _read_identifier(self, line: int, column: int):
        start = self.position
        while self.current_character() is not None:
            character = self.current_character()
            if not (character.isalnum() or character == "_"):
                break
            self.advance()

        lexeme = self.source[start:self.position]
        token_type = KEYWORDS.get(lexeme, TokenType.IDENTIFIER)
        return Token(token_type, lexeme, line, column)

    def _read_number(self, line: int, column: int):
        start = self.position

        while self.current_character() is not None and self.current_character().isdigit():
            self.advance()

        if self.current_character() == "." and self.peek() is not None and self.peek().isdigit():
            self.advance()
            while self.current_character() is not None and self.current_character().isdigit():
                self.advance()
            lexeme = self.source[start:self.position]
            return Token(TokenType.FLOAT_LIT, lexeme, line, column)

        lexeme = self.source[start:self.position]
        return Token(TokenType.INT_LIT, lexeme, line, column)
