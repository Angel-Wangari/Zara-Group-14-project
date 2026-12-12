# Integer, float and string literal recognition - Melissa (Week 2)

import re

try:
    from .tokens import TokenType
except ImportError:
    from tokens import TokenType

# Float is checked before int so "3.14" isn't split into 3 . 14
FLOAT_RE = re.compile(r"[0-9]+\.[0-9]+")
INT_RE = re.compile(r"[0-9]+")

# Anything stuck to a number (12x, 5., 1.2.3) makes it malformed
NUMBER_TAIL_RE = re.compile(r"[A-Za-z0-9_.]+", re.ASCII)

# Single-line, double-quoted, allows escapes like \"
STRING_RE = re.compile(r'"(?:\\[^\n]|[^"\\\n])*"')


def match_number(source, position):
    # Returns (token_type, lexeme, is_valid) or None
    match = FLOAT_RE.match(source, position)
    token_type = TokenType.FLOAT_LIT
    if match is None:
        match = INT_RE.match(source, position)
        token_type = TokenType.INT_LIT
    if match is None:
        return None

    tail = NUMBER_TAIL_RE.match(source, match.end())
    if tail is not None:
        return TokenType.INVALID, source[position:tail.end()], False
    return token_type, match.group(), True


def match_string(source, position):
    # Returns the lexeme, or None if unterminated
    match = STRING_RE.match(source, position)
    return None if match is None else match.group()