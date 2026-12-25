# Zara Compiler

Zara is a small statically typed, imperative, object-oriented language. This
repository contains its compiler, sample programs, and tests. The compiler
pipeline is:

```text
Lexer → Parser → Semantic Analysis → SDT/TAC → Optimizer → Codegen
```

See [the language grammar](docs/grammar.md) for syntax details and
[the target ISA notes](docs/Target_ISA.md) for assembly conventions.

## Requirements

- Python 3.10 or newer
- `pytest` to run the test suite

The compiler uses only the Python standard library; no runtime packages need
to be installed. There is no package build step.

## Setup

From the repository root, create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell, activate it with:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```

Install the test runner:

```bash
python -m pip install pytest
```

### Setup and run on Linux

From a Debian/Ubuntu-based distribution, install Python and the virtual
environment tools first:

```bash
sudo apt update
sudo apt install python3 python3-venv python3-pip
```

On Fedora/RHEL-based distributions, use:

```bash
sudo dnf install python3 python3-pip
```

Clone the repository if needed, then change to the repository root:

```bash
git clone https://github.com/Mystique-cmd/Zara-Group-14-project.git
cd Zara-Group-14-project
```

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install pytest
```

Run the test suite:

```bash
python -m pytest
```

Run the compiler with a sample Zara program:

```bash
python -m src.main samples/valid/week08_optimizations.zara
```

To keep the virtual environment active only for each shell session, repeat
`source .venv/bin/activate` when opening a new terminal. Deactivate it with:

```bash
deactivate
```

## Compile a Zara program

Run the compiler from the repository root with either form:

```bash
python -m src.main samples/valid/week08_optimizations.zara
# Or:
python src/main.py samples/valid/week08_optimizations.zara
```

By default, the compiler prints the AST, SDT output, unoptimized and optimized
three-address code (TAC), and an assembly summary. It writes assembly beside
the input file using the same name and an `.asm` extension.

For example, print tokens and the full generated assembly, and write assembly
to a chosen path:

```bash
python -m src.main samples/valid/week08_optimizations.zara \
  --tokens --print-assembly --output-asm build/week08.asm
```

Available options:

| Option | Purpose |
| --- | --- |
| `--parser topdown` | Use the default recursive-descent parser. |
| `--parser bottomup` | Use the bottom-up SLR parser. |
| `--trace` | With the bottom-up parser, print its parse trace. |
| `--tokens` | Print the token table. |
| `--translation-trace` | Print synthesized SDT attributes. |
| `--classes` | Print class hierarchy, layouts, and method lookup details. |
| `--no-optimize` | Skip TAC optimization. |
| `--no-codegen` | Stop after TAC optimization; do not write assembly. |
| `--output-asm PATH` | Choose where the `.asm` file is written. |
| `--print-assembly` (`--assembly`) | Print the complete generated assembly. |
| `--asm-trace` | Print a numbered assembly instruction trace. |

The compiler prints a success or failure summary and exits with status `0` on
success and nonzero on errors. Unsupported backend operations are reported as
code-generation errors rather than silently producing incomplete assembly. Use
`--no-codegen` when you want to inspect front-end, semantic, or TAC output
without requiring assembly generation.

## Supported Zara features

- **Types and declarations:** `int`, `float`, `string`, user-defined class
  types, arrays, and stacks; global and local variables.
- **Expressions and statements:** literals, variables, arithmetic and
  comparisons, assignment, function/method calls, field and array access,
  `if`/`else`, `for`, `do`/`while`, and `return`.
- **Functions and semantics:** typed parameters and return values, scoped
  declarations, type checking, argument validation, and diagnostics for
  undeclared names and invalid operations.
- **Object-oriented programming:** classes, fields, methods, single
  inheritance, member validation, object layout, and virtual method dispatch.
- **Compiler intermediate representations:** syntax-directed translation and
  three-address code generation.
- **Optimization:** constant folding, dead-code elimination, and
  loop-invariant code motion.
- **Target code:** generated and verified assembly for supported TAC
  operations, including function calls, control flow, and class objects.
- **Error handling:** lexical and syntax diagnostics, parser recovery, and
  semantic error reporting.

### Current implementation limits

The parser, semantic analyzer, TAC, and code generator do not support every
construct to the same extent. In particular, array allocation (`ARRAY_ALLOC`)
and float/string constants are not currently supported by assembly generation.
The lexer/parser operator set is also smaller than that of a general-purpose
language; consult [the grammar](docs/grammar.md) for the implemented syntax.
These programs can still be inspected through earlier compiler phases with
`--no-codegen`.

## Run the tests

With the virtual environment active:

```bash
pytest
```

## Repository layout

```text
src/                 Compiler phases and command-line driver
tests/               Unit and integration tests
samples/valid/       Example Zara programs
samples/invalid/     Programs containing expected errors
samples/errors/      Multi-phase error and recovery examples
docs/                Grammar, architecture, and phase specifications
```
