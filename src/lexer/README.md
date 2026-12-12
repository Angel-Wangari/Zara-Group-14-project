# Zara Lexical Analyzer — Core Lexer & Token Definitions (Week 2, Task 1)

This README documents **Task 1** of the Week 2 Lexical Analyzer: the token definitions, `Token` structure, and core `Lexer` loop.

## Implemented Components

### 1. Token Definitions (`src/lexer/tokens.py`)
- **`TokenType(Enum)`**: Defines all token categories from the Zara grammar:
  - **Keywords & Data Types**: `INT`, `INTEGER`, `FLOAT`, `STRING`, `ARRAY`, `STACK`, `VOID`, `IF`, `ELSE`, `DO`, `WHILE`, `FOR`, `FUNC`, `FUNCTION`, `RETURN`, `CLASS`, `EXTENDS`, `NEW`, `METHOD`
  - **Literals & Identifiers**: `IDENTIFIER`, `INT_LIT`, `FLOAT_LIT`, `STRING_LIT`
  - **Operators**: `ASSIGN` (`=`), `STAR` (`*`), `SLASH` (`/`), `MINUS` (`-`), `GREATER` (`>`), `EQUAL_EQUAL` (`==`)
  - **Delimiters**: `SEMICOLON` (`;`), `COMMA` (`,`), `DOT` (`.`), `LPAREN` (`(`), `RPAREN` (`)`), `LBRACE` (`{`), `RBRACE` (`}`), `LBRACKET` (`[`), `RBRACKET` (`]`)
  - **Special**: `EOF`, `INVALID`
- **`KEYWORDS`**: Dictionary mapping reserved keyword strings to their `TokenType`.

### 2. Token Class (`src/lexer/tokens.py`)
- **`Token(type_, lexeme, line=1, column=1)`**: Holds the `TokenType`, matched source text (`lexeme`), `line` number, and `column` number, with `__repr__` and `__eq__` support.

### 3. Core Lexer & `getNextToken` (`src/lexer/lexer.py`)
- **`Lexer(source, reporter=None)`**: Tracks `position`, `line`, and `column` across the input source.
- **`getNextToken()`**: Skips whitespace and comments and returns the next `Token` (or `Token(TokenType.EOF, "", line, column)` at end of input).
- **`tokenize()` / `scan()` / `lex()`**: Scans the entire source into a `list[Token]` ending with `EOF`.

## Usage

```python
from src.lexer.lexer import Lexer
from src.lexer.tokens import TokenType

lexer = Lexer("int x = 10;")
while True:
    token = lexer.getNextToken()
    print(token)
    if token.type == TokenType.EOF:
        break
```

## Running Tests

```bash
python -m unittest tests/test_lexer.py
```
