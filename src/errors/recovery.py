# TODO: recovery.py
class PanicModeRecovery:
    """Panic-mode helpers for parser and lexer recovery."""

    STATEMENT_SYNCHRONIZERS = {
        ";",
        "}",
        "else",
        "do",
        "for",
        "if",
        "return",
        "int",
        "float",
        "string",
        "array",
        "stack",
        "func",
        "class",
    }

    def __init__(self, synchronizers=None):
        if synchronizers is None:
            synchronizers = self.STATEMENT_SYNCHRONIZERS
        self.synchronizers = set(synchronizers)

    def synchronize(self, tokens, position: int) -> int:
        """Advance until a statement boundary or synchronization token."""
        while position < len(tokens):
            token = tokens[position]
            lexeme = getattr(token, "lexeme", "")
            if lexeme in self.synchronizers:
                return position
            position += 1
        return position

    def skip_invalid_token(self, tokens, position: int) -> int:
        """Skip one invalid token and continue parsing."""
        if position < len(tokens):
            return position + 1
        return position

    def recover_statement(self, tokens, position: int) -> int:
        """Move to the next semicolon or known statement-start boundary."""
        position = self.synchronize(tokens, position)
        while position < len(tokens):
            token = tokens[position]
            lexeme = getattr(token, "lexeme", "")
            if lexeme == ";":
                return position + 1
            if lexeme in self.synchronizers:
                return position
            position += 1
        return position
