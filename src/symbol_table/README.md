# Zara Compiler – Week 1: Symbol Table

## Overview

The Zara Symbol Table is the Week 1 implementation of the symbol table component for the Zara programming language. Zara supports `Integer`, `Float`, `String`, `Array` and `Stack` data types, together with control structures, subprograms and classes.

The symbol table stores information about identifiers declared in a Zara program. It supports the four core operations required for this stage: **adding, updating, searching and retrieving** symbols. It also validates declarations and assigned values and provides a formatted display of the stored symbols.

This implementation is written in Python and uses only the Python standard library.

## Files

| File | Purpose |
|---|---|
| `symbol.py` | Defines `DataType`, `Kind`, `RESERVED_WORDS` and the `Symbol` data class. |
| `symbol_table.py` | Defines `SymbolTableError` and implements `SymbolTable`, including insertion, updating, searching, retrieval, validation and display. |
| `test_symbol_table.py` | Contains 15 unit tests covering the main symbol table operations and validation rules, including declarations based on the sample Zara program. |
| `README.md` | Project documentation. |

Keep the three Python files in the same directory so that the imports work correctly.

## Requirements

- Python 3.9 or newer.
- No third-party packages are required.

## Running the tests

Open a terminal in the directory containing the files and run:

```bash
python -m unittest -v
```

The test file uses Python's built-in `unittest` framework. The tests cover representative functionality; they are not an exhaustive test of every possible input.

## Design

### Data types

The `DataType` enumeration defines the data types supported by the symbol table.

| Data type | Accepted values | Notes |
|---|---|---|
| `INTEGER` | Python `int` | Boolean values are rejected even though `bool` is a subclass of `int`. |
| `FLOAT` | Python `int` or `float` | Integer inputs are converted to `float`; infinity and NaN are rejected. |
| `STRING` | Python `str` | Stores string values. |
| `ARRAY` | `list` or `tuple` | Requires an `element_type` and a non-negative `size`. The value must contain exactly the declared number of elements. |
| `STACK` | `list` or `tuple` | Requires an `element_type`; the value can contain any number of elements. |

Array and stack elements must be of type `INTEGER`, `FLOAT` or `STRING`. Each element is checked against the declared element type.

### Symbol kinds

The `Kind` enumeration identifies what a symbol represents:

- `VARIABLE`
- `PARAMETER`
- `FUNCTION`
- `METHOD`
- `CLASS`

Variables and parameters require a declared data type and may hold values. Functions, methods and classes cannot hold assigned values in this implementation.

### The `Symbol` class

The `Symbol` data class represents an individual identifier and stores its declaration information.

| Field | Meaning |
|---|---|
| `name` | Identifier name. It must be a valid identifier and must not be reserved. |
| `kind` | The symbol kind, represented by a `Kind` value. |
| `data_type` | The declared data type. For functions and methods, this can represent the return type. |
| `value` | The current value. `None` indicates that no value has been assigned. |
| `element_type` | Element type used by arrays and stacks. |
| `size` | Required number of elements for an array. |
| `scope` | A scope label, such as `"global"` or a function name. In this version it is stored as information only. |
| `line` | Source-code declaration line, also used in duplicate-declaration messages. |
| `params` | Parameter information for functions and methods, for example `[("a", DataType.INTEGER)]`. |
| `parent_class` | Parent or owning class information for methods. |

The `type_label()` method returns a readable type representation, such as `integer`, `array<integer>[5]` or `stack<string>`. The `__str__()` method returns a formatted representation of the symbol.

### Identifier names and reserved words

A symbol name must be a non-empty, valid Python-style identifier and must not be one of the words in `RESERVED_WORDS`:

```text
if else do while for
function method return class
integer float string array stack
```

The reserved-word check is case-sensitive. For example, `while` is reserved, while `While` is not. The reserved-word set should be kept consistent with the keyword table used by the Week 2 Zara lexer.

## SymbolTable operations

The `SymbolTable` class stores symbols in a Python dictionary, using each symbol's name as its key. This provides average O(1) lookup by name and preserves insertion order in supported Python versions.

| Method | Purpose |
|---|---|
| `insert(symbol)` | Validates a `Symbol` object and its initial value, rejects duplicate names, stores it and returns the inserted symbol. |
| `update(name, value)` | Assigns a new value to an existing variable or parameter after type checking. |
| `contains(name)` | Returns `True` if the name exists in the table; otherwise returns `False`. |
| `lookup(name)` | Retrieves a symbol by name. Raises `SymbolTableError` if the name is not declared. |
| `get_all()` | Returns a new list of all symbols in declaration order. |
| `display()` | Prints the stored symbols in aligned columns. Long cell values are shortened with `...`. |
| `len(table)` | Returns the number of symbols stored in the table. |

### Validation and error handling

The symbol table validates declarations before storing them and checks values before updating a symbol. Invalid operations raise `SymbolTableError`.

| Situation | Error message contains |
|---|---|
| Empty or non-string name | `Symbol name cannot be empty` |
| Invalid identifier | `Invalid identifier` |
| Reserved identifier | `is a reserved word` |
| Invalid symbol kind | `Invalid symbol kind` |
| Invalid data type | `Invalid data type` |
| Value supplied for a function, method or class | `cannot hold a value` |
| Variable or parameter without a data type | `requires a data type` |
| Array or stack without a valid element type | `requires a valid element type` |
| Array without a valid size | `requires a non-negative integer size` |
| Duplicate name | `already declared` |
| Value does not match the declared scalar type | `Type mismatch` |
| Float overflow, infinity or NaN | `too large to convert to float` or `must be a finite float` |
| Invalid array or stack element | `Invalid element` |
| Incorrect array length | `requires exactly` |
| Array or stack assigned a non-list/tuple value | `expects a list or tuple` |
| Unknown name | `is not declared` |
| Attempt to assign to a function, method or class | `Cannot assign a value` |

A failed insertion does not add the symbol to the table. A failed update does not replace the symbol's existing value.

## Usage

### 1. Import the required classes

```python
from symbol import DataType, Kind, Symbol
from symbol_table import SymbolTable, SymbolTableError
```

### 2. Create a symbol table and insert declarations

```python
table = SymbolTable()

table.insert(
    Symbol("count", Kind.VARIABLE, DataType.INTEGER, value=10, line=1)
)

table.insert(
    Symbol(
        "scores",
        Kind.VARIABLE,
        DataType.ARRAY,
        value=[90, 85, 70],
        element_type=DataType.INTEGER,
        size=3,
        line=2,
    )
)
```

### 3. Search and retrieve a symbol

```python
if table.contains("count"):
    symbol = table.lookup("count")
    print(symbol.value)
```

`contains()` checks whether a name exists. `lookup()` returns the complete `Symbol` object.

### 4. Update a value

```python
table.update("count", 11)
print(table.lookup("count").value)
```

The new value is checked against the declared data type. For example, assigning `"eleven"` to an integer variable raises `SymbolTableError`.

### 5. Display the table

```python
table.display()
```

To retrieve all symbols without printing the formatted table:

```python
for symbol in table.get_all():
    print(symbol)
```

## Demonstration: sample Zara program

The following Zara-like program illustrates the declarations that can be represented in the symbol table. The syntax is illustrative and does not establish the final Zara grammar.

```text
1  integer count = 10;
2  float price = 19.99;
3  string title = "Zara";
4  array<integer>[5] scores = [90, 85, 70, 60, 100];
5  stack<string> history;
6
7  function integer add(integer a, integer b) {
8      integer total = a + b;
9      return total;
10 }
11
12 class Student {
13     string studentName = "Amina";
14     method string getName() { return studentName; }
15 }
```

The sample declarations can be represented by inserting corresponding `Symbol` objects. For example:

```python
table = SymbolTable()

table.insert(Symbol("count", Kind.VARIABLE, DataType.INTEGER, value=10, line=1))
table.insert(Symbol("price", Kind.VARIABLE, DataType.FLOAT, value=19.99, line=2))
table.insert(Symbol("title", Kind.VARIABLE, DataType.STRING, value="Zara", line=3))

table.insert(
    Symbol(
        "scores",
        Kind.VARIABLE,
        DataType.ARRAY,
        value=[90, 85, 70, 60, 100],
        element_type=DataType.INTEGER,
        size=5,
        line=4,
    )
)

table.insert(
    Symbol(
        "history",
        Kind.VARIABLE,
        DataType.STACK,
        element_type=DataType.STRING,
        line=5,
    )
)

table.insert(
    Symbol(
        "add",
        Kind.FUNCTION,
        DataType.INTEGER,
        line=7,
        params=[("a", DataType.INTEGER), ("b", DataType.INTEGER)],
    )
)
table.insert(Symbol("a", Kind.PARAMETER, DataType.INTEGER, scope="add", line=7))
table.insert(Symbol("b", Kind.PARAMETER, DataType.INTEGER, scope="add", line=7))
table.insert(Symbol("total", Kind.VARIABLE, DataType.INTEGER, scope="add", line=8))

table.insert(Symbol("Student", Kind.CLASS, line=12))
table.insert(
    Symbol(
        "studentName",
        Kind.VARIABLE,
        DataType.STRING,
        value="Amina",
        scope="Student",
        line=13,
    )
)
table.insert(
    Symbol(
        "getName",
        Kind.METHOD,
        DataType.STRING,
        scope="Student",
        line=14,
        parent_class="Student",
    )
)

table.display()
```

The display includes the declared symbols, their kinds, data types, values, scope labels and source lines. Symbols declared without an initial value, and functions, methods, classes and parameters, show `None` in the value column.

## Unit tests

`test_symbol_table.py` contains 15 representative unit tests. They cover:

1. Inserting and retrieving an integer variable.
2. Converting an integer input to a float value.
3. Inserting a string variable.
4. Inserting an array with valid elements and size.
5. Declaring a stack without an initial value.
6. Updating an existing variable.
7. Searching for existing and missing names.
8. Raising an error when retrieving an unknown name.
9. Rejecting duplicate declarations.
10. Rejecting reserved words.
11. Rejecting an incompatible scalar value without changing the stored value.
12. Rejecting an array with an incorrect number of elements.
13. Preventing assignment to a function.
14. Retrieving all symbols and checking the table length.
15. Checking declarations represented by the sample Zara program.

Run the tests using:

```bash
python -m unittest -v
```

## Known limitations

The following are limitations of the current Week 1 implementation:

- **Flat symbol table:** All names share one dictionary, so duplicate names are rejected even when their `scope` labels differ. The `scope` field stores information but does not implement scope-aware lookup.
- **No stack operations:** Stack values are represented as lists or tuples. Operations such as `push`, `pop` and `peek` are not implemented.
- **Mutable symbols and values:** A `Symbol` object and its stored list values can be modified directly, bypassing the validation performed by `insert()` and `update()`. Use `update()` for assignments.
- **Unused declaration fields:** Fields such as `element_type` and `size` are not rejected when supplied for data types that do not use them.
- **Unspecified integer range:** Python integers are used, and a Zara-specific integer range has not been defined.
- **No reset-to-unassigned operation:** `None` represents a value that has not been assigned. The current `update()` method does not provide a way to reset an assigned variable to this state.
- **No class-member or inheritance lookup:** `parent_class` stores class information but does not implement member resolution or inheritance.

## Next steps

- **Week 2 – Lexical analysis:** The lexer will define the identifier and keyword rules used when recognizing Zara source code.
- **Week 5 – Scope management and type checking:** Scope-aware symbol lookup and further type checking can build on this implementation.
- **Week 9 – Classes and inheritance:** Class-member lookup and inheritance support will require additional functionality beyond the current `parent_class` field.
