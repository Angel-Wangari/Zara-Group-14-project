DATA_TYPES = {
    "int": "INT",
    "float": "FLOAT",
    "string": "STRING",
    "array": "ARRAY",
    "stack": "STACK",
    "void": "VOID",
}

DOUBLE_CHAR_OPS = {
    "==": "EQ",
}

SINGLE_CHAR_OPS = {
    "=": "ASSIGN",
    "*": "STAR",
    "/": "SLASH",
    "-": "MINUS",
    ">": "GT",
}

DELIMITERS = {
    ";": "SEMICOLON",
    ",": "COMMA",
    ".": "DOT",
    "(": "LPAREN",
    ")": "RPAREN",
    "{": "LBRACE",
    "}": "RBRACE",
    "[": "LBRACKET",
    "]": "RBRACKET",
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
    """Return token name if word is a Zara data/return type, otherwise None."""
    return DATA_TYPES.get(word)


if __name__ == "__main__":
    sample = "array stack == = * / - > ; , . ( ) { } [ ]"
    i = 0
    while i < len(sample):
        if sample[i].isspace():
            i += 1
            continue
        op = match_operator(sample, i)
        if op:
            lexeme, tok, step = op
            print(f"OP:    {lexeme!r} -> {tok}")
            i += step
            continue
        delim = match_delimiter(sample, i)
        if delim:
            lexeme, tok, step = delim
            print(f"DELIM: {lexeme!r} -> {tok}")
            i += step
            continue
        j = i
        while j < len(sample) and (sample[j].isalnum() or sample[j] == "_"):
            j += 1
        word = sample[i:j]
        dtype = match_data_type(word)
        if dtype:
            print(f"TYPE:  {word!r} -> {dtype}")
        i = j
