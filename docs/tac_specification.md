# Zara Formal Three-Address Code (TAC) Specification

This document defines the formal Three-Address Code (TAC) intermediate representation used by `src/ir/tac_generator.py`.

---

## 1. Operands (`TACOperand`)

Every operand in a `TACInstruction` is represented by a `TACOperand(kind, value)` with one of the following `OperandKind` values:

| Kind | Description | Example |
| :--- | :--- | :--- |
| `temp` | Compiler-generated temporary (`t0`, `t1`, ...) | `t0` |
| `var` | Source-level variable identifier | `x`, `count` |
| `const` | Literal constant (`int`, `float`, `bool`, `str`, `null`) | `42`, `true`, `"hi"` |
| `label` | Control-flow target label (`L0`, `L1`, ...) | `L0` |
| `func` | Function or method identifier | `main`, `add` |
| `type` | Type name (used in allocations) | `int`, `Point` |

---

## 2. Instruction Format (`TACInstruction`)

Each instruction has the quadruple form:

```text
TACInstruction(op: TACOp, result: Optional[TACOperand], arg1: Optional[TACOperand], arg2: Optional[TACOperand], comment: Optional[str])
```

### 2.1 Arithmetic, Relational, and Logical Operations

| Opcode | Syntax | Semantics |
| :--- | :--- | :--- |
| `ADD`, `SUB`, `MUL`, `DIV`, `MOD` | `result = arg1 <op> arg2` | Binary arithmetic (`+`, `-`, `*`, `/`, `%`) |
| `EQ`, `NE`, `LT`, `LE`, `GT`, `GE` | `result = arg1 <op> arg2` | Relational comparison (`==`, `!=`, `<`, `<=`, `>`, `>=`) |
| `AND`, `OR` | `result = arg1 <op> arg2` | Logical binary (`&&`, `\|\|`) |
| `NEG` | `result = -arg1` | Unary arithmetic negation |
| `NOT` | `result = !arg1` | Unary logical negation |

### 2.2 Copy / Assignment

| Opcode | Syntax | Semantics |
| :--- | :--- | :--- |
| `ASSIGN` | `result = arg1` | Copy value of `arg1` into `result` |

### 2.3 Control Flow

| Opcode | Syntax | Semantics |
| :--- | :--- | :--- |
| `LABEL` | `result:` | Define jump target label |
| `GOTO` | `goto result` | Unconditional jump to `result` |
| `IF_TRUE` | `ifTrue arg1 goto result` | Jump to `result` if `arg1` is truthy |
| `IF_FALSE` | `ifFalse arg1 goto result` | Jump to `result` if `arg1` is falsy |

### 2.4 Functions and Calls

| Opcode | Syntax | Semantics |
| :--- | :--- | :--- |
| `FUNC_BEGIN` | `func_begin arg1` | Mark the entry point of function or method `arg1` |
| `FUNC_END` | `func_end arg1` | Mark exit of function `arg1` |
| `PARAM_DECL` | `param_decl arg1 result` | Bind formal parameter `result` of type `arg1` at function entry |
| `PARAM` | `param arg1` | Push/stage argument `arg1` for upcoming call |
| `CALL` | `result = call arg1, arg2` | Call function `arg1` with `arg2` arguments; store return in `result` |
| `RETURN` | `return [arg1]` | Return from function, optionally with value `arg1` |

### 2.5 Memory, Arrays, and Objects

| Opcode | Syntax | Semantics |
| :--- | :--- | :--- |
| `ARRAY_ALLOC` | `result = alloc_array arg1, arg2` | Allocate array of type `arg1` and size `arg2` |
| `LOAD_INDEX` | `result = arg1[arg2]` | Load element at index `arg2` from `arg1` |
| `STORE_INDEX` | `result[arg1] = arg2` | Store `arg2` into `result` at index `arg1` |
| `LOAD_MEMBER` | `result = arg1.arg2` | Load member `arg2` from object `arg1` |
| `STORE_MEMBER` | `result.arg1 = arg2` | Store `arg2` into member `arg1` of `result` |
| `NEW` | `result = new arg1` | Allocate new instance of type `arg1` |
| `CLASS_BEGIN` | `class_begin arg1` | Mark start of class `arg1` |
| `CLASS_END` | `class_end arg1` | Mark end of class `arg1` |

Function declarations emit `FUNC_BEGIN`, one `PARAM_DECL` for each formal
parameter, their body instructions (including explicit `RETURN` instructions),
and `FUNC_END`. Methods use a class-qualified entry name such as `Counter.bump`.
Call expressions evaluate arguments left-to-right before emitting their `PARAM`
instructions, then emit a `CALL` into a fresh temporary; method call targets use
their member path, such as `car.fastTravel`.

---

## 3. Bottom-Up AST Traversal

`TACGenerator.generate(node)` resets internal counters (`t0`, `L0`), traverses the AST bottom-up via `visit(node)` (which dispatches to `visit_<NodeClassName>` or `generic_visit`), and returns the flat `List[TACInstruction]` in execution order.
