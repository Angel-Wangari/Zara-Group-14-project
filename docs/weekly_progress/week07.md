# Week 7 Progress: Three-Address Code Integration

## Work completed

- Integrated the combined TAC generator into `src/main.py` after semantic analysis and syntax-directed translation.
- Added `src/ir/tac_printer.py` to print numbered TAC instructions in the terminal.
- Assembled the existing expression/assignment, control-flow and base TAC visitors through `src/ir/zara_tac_generator.py`.
- Preserved logical negation support and added object-allocation handling for `new ClassName()` expressions in the integrated generator.
- Added four valid Zara examples covering arithmetic and assignments, nested if-else statements, for/do-while loops, and function/method calls with arguments and return values.
- Added integration tests for expression flattening, operand limits, temporary definition order and numbering, jump target validity, parameter-before-call ordering, and printer output.
- Saved representative terminal TAC output in `docs/week07_tac_output.txt`.

## Verification

Run the complete test suite from the project root:

```bash
PYTHONPATH=src python -m pytest -q
```

Result: **315 passed, 36 subtests passed**.

Run each Week 7 sample through the compiler:

```bash
PYTHONPATH=src python src/main.py samples/valid/week07_arithmetic.zara
PYTHONPATH=src python src/main.py samples/valid/week07_if_else.zara
PYTHONPATH=src python src/main.py samples/valid/week07_loops.zara
PYTHONPATH=src python src/main.py samples/valid/week07_functions.zara
```

Result: all four samples completed lexical analysis, parsing, semantic analysis, syntax-directed translation and TAC generation successfully.

## Output

See `docs/week07_tac_output.txt` for the generated TAC from all four sample programs.
