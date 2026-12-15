# Top-Down vs Bottom-Up Parsing in the Zara Compiler (Week 4)

Zara has two parsers that build the same AST from the same tokens.

- **Top-down:** hand-written recursive descent (`src/parser/recursive_descent.py`, `expr_assign.py`, `parse_functions.py`).
- **Bottom-up:** table-driven SLR(1) parser (`src/parser/bottom_up.py`). The grammar is a list of rules, the ACTION and GOTO tables are generated from it (95 productions, 162 states), and one small driver loop (`LRParser`) reads the tables.

Choose one from the command line:

```
python -m src.main program.zara --parser topdown
python -m src.main program.zara --parser bottomup
python -m src.main program.zara --parser bottomup --trace
```

## How each one works

**Top-down** starts from the start symbol and expands it, predicting what the input must look like. Each grammar rule is a Python method (`parse_if_statement`, `parse_additive`, ...) and the call stack is the parse stack. Operator precedence comes from the order of the methods: `parse_additive` calls `parse_multiplicative`, so `*` binds tighter than `-`.

**Bottom-up** starts from the tokens and builds upwards. It shifts tokens onto a stack and, when the top of the stack matches the right-hand side of a rule, reduces it to the rule's left-hand side. Precedence is encoded in the grammar levels (`additive`, `multiplicative`) and the tables decide shift or reduce. The `--trace` option prints this stack at every step. For example, `int x = 5 - 2 * 3;` takes 35 steps: after the `-` is shifted, the parser sees `*` and shifts instead of reducing, which is why `2 * 3` is grouped first.

## Comparison

| | Top-down (recursive descent) | Bottom-up (SLR) |
|---|---|---|
| Grammar to code | Each rule is written by hand as a method | Rules are data; tables are generated |
| Parse stack | Python call stack (hidden) | Explicit stack of states and symbols (can be traced) |
| Left recursion | Not allowed; rewritten as loops | Handled directly (`additive -> additive MINUS multiplicative`) |
| Grammar class | LL(1)-style, one token of lookahead | SLR(1), a larger class of grammars |
| Ambiguity | Avoided by how the code is written | Shows up as table conflicts that must be resolved |
| Error messages | Specific ("Expected ';' after assignment") because the parser knows what it expected | Generic ("Unexpected token X in state N") |
| Error recovery | Panic mode: skip to `;` or `}` | Panic mode: skip to `;` or `}`, then pop states until an action exists |
| Adding a language feature | Write or edit a method | Add a rule, regenerate tables, check conflicts |
| Debugging | Normal Python debugging | Read the stack trace log |

## Conflicts

The bottom-up generator reports one shift/reduce conflict, on `;` after `postfix = expr`: shift it to finish an `AssignStmt`, or reduce to an expression statement. The table prefers **shift**, so `x = 1;` becomes an `AssignStmt`. The top-down parser never has this problem because it looks at the next token and decides in code. See the conflict notes in `docs/grammar.md`.

## Results

For every valid program in `tests/test_parser_equivalence.py` (declarations, precedence, unary minus, assignment, if/else, for, do-while, functions, calls, classes with inheritance, nested blocks) both parsers produce an identical AST, compared node by node.

One known difference: the bottom-up grammar has no rule for class-typed variables (`SportsCar car = new SportsCar();`), which the top-down parser accepts. It is recorded as an expected failure in the tests. Adding `object_decl -> IDENTIFIER IDENTIFIER opt_init SEMICOLON` to the bottom-up rules fixes it and adds no new conflicts.

## Conclusion

Recursive descent is easier to write, read and debug, and gives better error messages, so it suits a small language like Zara. The bottom-up parser needs more setup but handles a wider class of grammars, makes left recursion natural, and its table construction exposes ambiguities in the grammar before any program is parsed. Having both, and checking that they agree, is also a useful test of the grammar itself.