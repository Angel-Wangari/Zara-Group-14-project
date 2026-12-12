try:
    from .tokens import TokenType
except ImportError:
    from tokens import TokenType

DATA_TYPES: dict[str, TokenType] = {
    "int": TokenType.INT,
    "integer": TokenType.INTEGER,
    "float": TokenType.FLOAT,
    "string": TokenType.STRING,
    "array": TokenType.ARRAY,
    "stack": TokenType.STACK,
    "void": TokenType.VOID,
}

DOUBLE_CHAR_OPS: dict[str, TokenType] = {
    "==": TokenType.EQUAL_EQUAL,
}

SINGLE_CHAR_OPS: dict[str, TokenType] = {
    "=": TokenType.ASSIGN,
    "*": TokenType.STAR,
    "/": TokenType.SLASH,
    "-": TokenType.MINUS,
    ">": TokenType.GREATER,
}

DELIMITERS: dict[str, TokenType] = {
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


def match_operator(source: str, pos: int):
    """Match a two-character operator before a single-character operator."""
    two_char = source[pos : pos + 2]
    if two_char in DOUBLE_CHAR_OPS:
        return two_char, DOUBLE_CHAR_OPS[two_char], 2

    one_char = source[pos : pos + 1]
    if one_char in SINGLE_CHAR_OPS:
        return one_char, SINGLE_CHAR_OPS[one_char], 1

    return None


def match_delimiter(source: str, pos: int):
    """Match a delimiter character at index pos."""
    ch = source[pos : pos + 1]
    if ch in DELIMITERS:
        return ch, DELIMITERS[ch], 1
    return None


def match_data_type(word: str):
    """Return TokenType if word is a Zara data/return type, otherwise None."""
    return DATA_TYPES.get(word)
