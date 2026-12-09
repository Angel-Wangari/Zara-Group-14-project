# Week 1 Report: Symbol Table and Scope Management

## Objective

The Week 1 objective was to implement the Zara compiler's symbol table and establish the basic scope structure needed for subprogram declarations. The implementation supports identifiers, symbol kinds, the five Zara data types, declaration lookup, value updates, and nested scopes.

## Implementation Overview

The symbol table is implemented in `src/symbol_table/` using Python classes and dictionaries.

- `Symbol` represents one compiler identifier and stores its name, kind, data type, value, scope, source line, parameters, and class information.
- `DataType` defines the five supported types: integer, float, string, array, and stack.
- `Kind` defines variables, parameters, functions, methods, and classes.
- `SymbolTable` stores symbols by name and provides insert, update, search, lookup, and retrieval operations.
- `ScopeManager` organizes symbols according to global and subprogram scopes.

## Data Type Support

### 1. Integer

Integer symbols accept Python `int` values. Boolean values are rejected because they are not valid integer declarations in Zara. An integer declaration must provide a valid integer value, and updates are rejected with `SymbolTableError` when the supplied value is not an integer.

Example:

```python
Symbol("count", Kind.VARIABLE, DataType.INTEGER, value=10)
```

### 2. Float

Float symbols accept integer or float values. Integer values are converted to floating-point values. Boolean values, non-numeric values, NaN, and infinite values are rejected.

Example:

```python
Symbol("price", Kind.VARIABLE, DataType.FLOAT, value=19.99)
```

### 3. String

String symbols accept only Python `str` values. Updating or initializing a string symbol with a number or other value raises `SymbolTableError`.

Example:

```python
Symbol("title", Kind.VARIABLE, DataType.STRING, value="Zara")
```

### 4. Array

Array symbols require:

- A declared positive integer size.
- An element data type.
- A list or tuple containing exactly the declared number of elements.

Each element is checked against the declared element type. Tuple values are normalized to lists in the symbol table.

Example:

```python
Symbol(
    "scores",
    Kind.VARIABLE,
    DataType.ARRAY,
    value=[90, 85, 70],
    element_type=DataType.INTEGER,
    size=3,
)
```

The array's readable type label is, for example, `array<integer>[3]`.

### 5. Stack

Stack symbols require a declared element type. The implementation supports a sequence of elements or a single value that matches the declared element type. Lists and tuples are normalized to lists, and each element is type checked.

Example:

```python
Symbol(
    "history",
    Kind.VARIABLE,
    DataType.STACK,
    element_type=DataType.STRING,
)
```

## Symbol Operations

### Add

`SymbolTable.insert()` validates the `Symbol` object, identifier name, reserved words, kind, data type, array or stack metadata, and initial value. A symbol cannot be declared twice. Failed insertions do not change the table.

### Search

`SymbolTable.contains()` checks whether a name exists and returns a boolean. `SymbolTable.lookup()` returns the complete `Symbol` object or raises `SymbolTableError` when it is undeclared.

### Update

`SymbolTable.update()` searches for an existing symbol and allows assignment only for variables and parameters. The new value is checked against the declared data type before replacing the existing value. A failed update leaves the old value unchanged.

### Retrieve

`SymbolTable.get_all()` returns all symbols in declaration order. `SymbolTable.__len__()` reports the number of stored symbols.

## Subprogram and Scope Management

### Scope Structure

A `Scope` represents one lexical scope and contains:

- A scope name.
- A link to its parent scope.
- Its own `SymbolTable`.

The `ScopeManager` creates a global scope during initialization and maintains a scope stack.

```text
Global Scope
└── Subprogram Scope
    └── Nested Block Scope
```

### Entering a Scope

`ScopeManager.enter_scope(name)` creates a child scope with the current scope as its parent, then pushes it onto the scope stack. A subprogram name can therefore be used to identify its scope.

### Defining a Symbol

`ScopeManager.define(symbol)` adds the symbol to the current scope. `Scope.define()` sets the symbol's `scope` field to the scope name before inserting it into the local symbol table.

### Shadowing

Symbols declared in an inner scope may use the same name as a symbol in an outer scope. The inner declaration shadows the outer declaration for the duration of that scope.

### Lookup

`ScopeManager.lookup(name)` searches from the active scope outward through each parent scope. The search checks the innermost scope first and stops when the symbol is found.

This supports:

- Local subprogram symbol lookup.
- Access to enclosing or global symbols.
- Shadowing of outer declarations.
- Rejection of names not declared anywhere in the active scope chain.

### Exiting a Scope

`ScopeManager.exit_scope()` removes the active scope from the stack and restores the parent scope. The global scope cannot be removed. This ensures that symbols declared in a subprogram are no longer active after its scope is exited.

## Validation and Bad-Case Handling

The implementation rejects:

- Empty, invalid, or reserved identifiers.
- Invalid symbol kinds or missing data types.
- Initial values for functions, methods, and classes.
- Boolean integer values.
- Wrong scalar types.
- Invalid finite-float values.
- Arrays with invalid sizes, element types, or lengths.
- Stacks with invalid element types.
- Duplicate declarations.
- Updates to unknown, function, method, or class symbols.
- Attempts to exit the global scope.

A failed declaration or update raises `SymbolTableError` and does not corrupt the existing symbol table state.

## Testing

Automated tests verify both normal operations and bad scenarios. Coverage includes integer, float, string, array, stack, and scope behavior. It also checks duplicate declarations, unknown symbols, invalid types, scope shadowing, nested lookup, scope exit, and failed insertions or updates.

The test suite can be run from the project root with:

```bash
python -m unittest discover -s tests -v
```

## Conclusion

The Week 1 symbol table provides a validated in-memory implementation of Zara identifiers and values. The scope manager separates declarations into global and nested subprogram scopes, supports shadowing, and performs lookup from the innermost active scope to the global scope. This structure establishes the foundation for later semantic analysis, syntax-directed translation, and intermediate-code generation.
