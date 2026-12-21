from enum import Enum, auto


class TokenType(Enum):
    # Keywords
    INT = auto()
    INTEGER = auto()
    FLOAT = auto()
    STRING = auto()
    ARRAY = auto()
    STACK = auto()
    VOID = auto()
    IF = auto()
    ELSE = auto()
    DO = auto()
    WHILE = auto()
    FOR = auto()
    FUNC = auto()
    FUNCTION = auto()
    RETURN = auto()
    CLASS = auto()
    EXTENDS = auto()
    NEW = auto()
    METHOD = auto()
    THIS = auto()
    SUPER = auto()
    PUBLIC = auto()
    PRIVATE = auto()

    # Literals and identifiers
    IDENTIFIER = auto()
    INT_LIT = auto()
    FLOAT_LIT = auto()
    STRING_LIT = auto()

    # Operators
    ASSIGN = auto()
    STAR = auto()
    SLASH = auto()
    MINUS = auto()
    GREATER = auto()
    EQUAL_EQUAL = auto()

    # Delimiters
    SEMICOLON = auto()
    COMMA = auto()
    DOT = auto()
    LPAREN = auto()
    RPAREN = auto()
    LBRACE = auto()
    RBRACE = auto()
    LBRACKET = auto()
    RBRACKET = auto()

    EOF = auto()
    INVALID = auto()


KEYWORDS = {
    "int": TokenType.INT,
    "integer": TokenType.INTEGER,
    "float": TokenType.FLOAT,
    "string": TokenType.STRING,
    "array": TokenType.ARRAY,
    "stack": TokenType.STACK,
    "void": TokenType.VOID,
    "if": TokenType.IF,
    "else": TokenType.ELSE,
    "do": TokenType.DO,
    "while": TokenType.WHILE,
    "for": TokenType.FOR,
    "func": TokenType.FUNC,
    "function": TokenType.FUNCTION,
    "return": TokenType.RETURN,
    "class": TokenType.CLASS,
    "extends": TokenType.EXTENDS,
    "new": TokenType.NEW,
    "method": TokenType.METHOD,
    "this": TokenType.THIS,
    "super": TokenType.SUPER,
    "public": TokenType.PUBLIC,
    "private": TokenType.PRIVATE,
}


class Token:
    def __init__(self, type_: TokenType, lexeme: str, line: int = 1, column: int = 1):
        self.type = type_
        self.lexeme = lexeme
        self.line = line
        self.column = column

    def __repr__(self) -> str:
        return f"Token({self.type.name}, {self.lexeme!r}, line={self.line}, column={self.column})"

    def __eq__(self, other):
        if not isinstance(other, Token):
            return NotImplemented
        return (
            self.type == other.type
            and self.lexeme == other.lexeme
            and self.line == other.line
            and self.column == other.column
        )
