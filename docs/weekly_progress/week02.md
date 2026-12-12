
# Week 2 Progress: Lexical Analysis

## 1. Main File Update

Worked on `src/main.py`, the main entry point for running the lexer.

The file reads a Zara source file, initializes the Lexer and ErrorReporter, processes the source code and displays the generated tokens with their types, lexemes and source positions.

## 2. Regex Review

Reviewed Melissa's identifier and literal recognition implementations against the Zara grammar specification.

### Identifier Recognition (`identifiers.py`)

- Reviewed the identifier regex and confirmed that it supports letters and underscores at the beginning, followed by letters, digits or underscores.
- Checked keyword lookup and the separation between keywords and ordinary identifiers.
- Identified that `integer`, `function` and `method` are included in the keyword table but are not defined as keywords in the current grammar.

### Literal Recognition (`literals.py`)

- Reviewed integer and floating-point recognition.
- Confirmed that floating-point patterns are checked before integer patterns.
- Reviewed malformed number detection, including cases such as `12x`, `5.` and `1.2.3`.
- Reviewed string recognition and escape handling.
- Identified that the string regex accepts any escaped character, although the grammar does not specify the supported escape sequences.

### Review Feedback

Prepared comments for Melissa's pull request highlighting the keyword inconsistencies and the need to clarify supported string escape sequences.

## 3. Unit Testing

Created `tests/test_lexer.py` using Python's unittest framework.

The tests cover:

- Keyword and identifier recognition.
- Integer, float and string literals.
- Operators and delimiters.
- Single-line and block comments.
- Token line and column positions.
- End-of-file handling.
- Invalid characters and malformed numbers.
- Unterminated strings and block comments.

## 4. Valid Lexer Test Sample

Created `samples/valid/week02_lexer_test.zara`.

The sample contains Zara declarations, functions, classes, inheritance, control flow, expressions, object creation and different comment styles.

It is intended to exercise the lexical elements defined in the Zara grammar and supported by the lexer.

## 5. Files Worked On

- `src/main.py`
- `tests/test_lexer.py`
- `samples/valid/week02_lexer_test.zara`
- `docs/weekly_progress/week02.md`

## 6. Outstanding Work

- Submit regex review feedback on Melissa's pull request.
- Run the lexer unit tests and resolve any failures.
- Verify the valid sample using the lexer.
