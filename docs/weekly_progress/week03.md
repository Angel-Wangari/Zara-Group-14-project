# Week 3 Progress Report

## Tasks and Contributions

During Week 3, the group worked on developing the Zara parser and integrating the different parser components.

The work was divided as follows:

1. **Melissa:** Defined the AST node classes, formalised the grammar using EBNF and developed the core parser class.
2. **Mitchell:** Implemented recursive descent parsing for arithmetic and logical expressions, operator precedence, relational operators and variable assignment.
3. **Hillary:** Implemented parsing for if statements, for loops and do-while loops.
4. **Angel:** Implemented function declaration parsing, panic-mode error recovery and invalid test cases for parser error handling.
5. **Gladys:** Worked on connecting the lexer output to the parser in `main.py`, creating an AST printing helper and writing unit tests for if statements and for loops.

## Files Involved

- `src/parser/ast_nodes.py`
- `docs/grammar.md`
- `src/parser/recursive_descent.py`
- `src/parser/expr_assign.py`
- `src/parser/parse_functions.py`
- `src/parser/error_recovery.py`
- `samples/invalid/`
- `tests/`
- `main.py`

## Progress

The group worked on implementing the main components of the Zara parser, including declarations, expressions, control-flow statements and functions. Error handling, AST output and integration between the lexer and parser were also addressed.

## Pending Work

- Integrate the individual parser components.
- Run and review the relevant unit tests.
- Verify that valid Zara programs parse correctly.
- Verify that invalid programs produce appropriate syntax errors and that parsing can recover where possible.