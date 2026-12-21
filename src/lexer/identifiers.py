# Identifier recognition and keyword lookup table - Melissa (Week 2)

import re

try:
    from .tokens import TokenType
except ImportError:
    from tokens import TokenType

# Letter or underscore, then letters, digits or underscores
IDENTIFIER_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*", re.ASCII)

KEYWORD_TABLE = {
    # Data types
    "int": TokenType.INT,
    "float": TokenType.FLOAT,
    "string": TokenType.STRING,
    "array": TokenType.ARRAY,
    "stack": TokenType.STACK,
    "void": TokenType.VOID,
    # Control flow
    "if": TokenType.IF,
    "else": TokenType.ELSE,
    "do": TokenType.DO,
    "while": TokenType.WHILE,
    "for": TokenType.FOR,
    # Subprograms
    "func": TokenType.FUNC,
    "return": TokenType.RETURN,
    # Object-oriented
    "class": TokenType.CLASS,
    "extends": TokenType.EXTENDS,
    "new": TokenType.NEW,
    "this": TokenType.THIS,
    "super": TokenType.SUPER,
    "public": TokenType.PUBLIC,
    "private": TokenType.PRIVATE,
    # Aliases
    "integer": TokenType.INTEGER,
    "function": TokenType.FUNCTION,
    "method": TokenType.METHOD,
}


def lookup_keyword(word):
    return KEYWORD_TABLE.get(word, TokenType.IDENTIFIER)


def is_keyword(word):
    return word in KEYWORD_TABLE


def match_identifier(source, position):
    # Returns (token_type, lexeme) or None
    match = IDENTIFIER_RE.match(source, position)
    if match is None:
        return None
    lexeme = match.group()
    return lookup_keyword(lexeme), lexeme
