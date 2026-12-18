# Week 5 Semantic Analysis Integration & Test Report

## Pipeline Integration (`src/main.py`)

`src/main.py` now runs `ExtendedSemanticAnalyzer(reporter).analyze(ast)` automatically immediately after syntax analysis succeeds.

- If lexical, syntax, or semantic errors occur, diagnostics are printed and `main.py` exits with code `1`.
- If all passes succeed, it prints `Semantic analysis completed (0 errors).` and exits with code `0`.

## Valid Test Programs (Zero False Positives)

| Sample File                                          | Features Covered                                                                                                          | Expected Result                           | Exit Code |
| :--------------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------ | :---------------------------------------- | :-------: |
| `samples/valid/week05_semantic_core.zara`            | Global/local vars, arithmetic (`-`), relational (`>`), `if`, scope shadowing, `int`/`float` compatibility, function calls | `Semantic analysis completed (0 errors).` |    `0`    |
| `samples/valid/week05_semantic_collections_oop.zara` | Arrays (`array scores[3]`), stacks (`stack history`), classes, inheritance, `new`, inherited method call (`car.start()`)  | `Semantic analysis completed (0 errors).` |    `0`    |

## Invalid Test Programs & Expected Error Messages

| Sample File                                         | Error Category           | Exact Expected Error Message                                                                                                  | Exit Code |
| :-------------------------------------------------- | :----------------------- | :---------------------------------------------------------------------------------------------------------------------------- | :-------: |
| `samples/invalid/week05_type_mismatch.zara`         | Type mismatch            | `semantic error [TypeMismatchError] at line 2, column 13: Type mismatch in initializer for 'x': expected integer, got string` |    `1`    |
| `samples/invalid/week05_undeclared_variable.zara`   | Undeclared variable      | `semantic error [UndeclaredSymbolError] at line 2, column 13: Undeclared symbol 'missingVar'`                                 |    `1`    |
| `samples/invalid/week05_duplicate_declaration.zara` | Duplicate declaration    | `semantic error [RedeclarationError] at line 3: Redeclaration of symbol 'x' (previously declared at line 2)`                  |    `1`    |
| `samples/invalid/week05_wrong_arg_count.zara`       | Wrong function arg count | `semantic error [FunctionValidationError] at line 6, column 16: Function 'add' expects 2 argument(s), got 1`                  |    `1`    |
| `samples/invalid/week05_wrong_arg_type.zara`        | Wrong function arg type  | `semantic error [TypeMismatchError] at line 6, column 16: Type mismatch in argument 2 to 'add': expected integer, got string` |    `1`    |
| `samples/invalid/week05_invalid_array_index.zara`   | Invalid array index type | `semantic error [TypeMismatchError] at line 3, column 12: Type mismatch in index: expected integer, got string`               |    `1`    |
| `samples/invalid/week05_stack_violation.zara`       | Stack type violation     | `semantic error [TypeMismatchError] at line 3, column 18: Type mismatch in indexing: expected array, got stack`               |    `1`    |

## Observations for Team

- **Operator note:** The Zara lexer supports `-`, `*`, and `/` (not `+`), so Week 5 samples use `-` for arithmetic.
- **Inherited fields:** `ExtendedSemanticAnalyzer` resolves inherited methods via `_class_chain()`, while direct references to inherited parent fields inside subclass method bodies currently raise `UndeclaredSymbolError`.

## Verification

Automated tests live in `tests/test_week05_integration.py` and run via:

```bash
PYTHONPATH=src python -m unittest discover -s tests -p "test_*.py" -v
```
