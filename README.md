- Gaitho Hillary C026-01-0801/2024
- Gladys Thuo C026-01-2342/2024
- Michelle Barongo C026-01-0731/2024
- Angel Wangari C026-01-2622/2024
- Melisa Mugure C026-01-0782/2024

## Project Structure

```text
Zara-Compiler-2026-GroupX/
├── README.md                  # members, reg numbers, roles, setup, run instructions, features
├── CONTRIBUTIONS.md           # per-member work record (required for submission)
├── docs/
│   ├── technical_report.md    # architecture, implementation, testing, challenges
│   ├── grammar.md             # Zara grammar (BNF/EBNF), shared by every phase
│   ├── weekly_progress/
│   │   └── Week1_Report.md    # Week 1 symbol table and scope report
│   └── architecture.png       # pipeline diagram for the video (planned)
├── src/
│   ├── main.py                # driver: runs all phases in order
│   ├── symbol_table/          # Week 1
│   │   ├── symbol.py
│   │   ├── symbol_table.py
│   │   ├── display.py
│   │   ├── demo_week1.py
│   │   └── README.md
│   ├── lexer/                 # Week 2
│   │   ├── tokens.py          # token types + regex patterns
│   │   └── lexer.py
│   ├── parser/
│   │   ├── ast_nodes.py       # AST classes, shared by later phases
│   │   ├── recursive_descent.py   # Week 3
│   │   └── bottom_up.py           # Week 4 (shift-reduce/LR)
│   ├── semantic/              # Week 5
│   │   ├── type_checker.py
│   │   └── scope_manager.py
│   ├── translation/           # Week 6 (syntax-directed translation)
│   │   └── sdt.py
│   ├── ir/                    # Week 7
│   │   └── tac_generator.py
│   ├── optimizer/             # Week 8
│   │   ├── constant_folding.py
│   │   ├── dead_code.py
│   │   └── loop_invariant.py
│   ├── oop/                   # Week 9 (class table, inheritance, method resolution)
│   │   └── class_table.py
│   ├── codegen/               # Week 10
│   │   └── assembly_gen.py
│   └── errors/                # Week 11
│       ├── error_reporter.py
│       └── recovery.py
├── tests/
│   ├── test_symbol_table.py
│   ├── test_lexer.py
│   ├── test_parser.py
│   ├── test_semantic.py
│   ├── test_tac.py
│   ├── test_optimizer.py
│   ├── test_oop.py
│   ├── test_codegen.py
│   └── test_errors.py
├── samples/
│   ├── valid/                 # programs that compile successfully (.zara)
│   └── invalid/               # lexical, syntax and semantic error programs
└── .gitignore
```

## Run the compiler

Run the full Lexer → Parser → Semantic Analysis → SDT/TAC → Optimizer → Codegen
pipeline with:

```bash
python src/main.py samples/valid/week08_optimizations.zara --tokens --print-assembly
```

The AST, unoptimized TAC, optimized TAC, and compilation error summary are
printed by default. `--tokens` prints the token table, `--print-assembly`
(alias: `--assembly`) prints the complete generated assembly, and
`--output-asm PATH` selects the assembly file. Use `--no-optimize` or
`--no-codegen` to skip those later pipeline stages.
