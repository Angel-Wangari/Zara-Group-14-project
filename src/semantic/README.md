
# Zara Compiler - Scope Management

## 1. Introduction

The Scope Management module is part of the semantic analysis component of the Zara programming language compiler.

Its main purpose is to manage variable declarations and their visibility within different parts of a Zara program.

It allows the compiler to handle global variables, local variables, nested scopes, and variable lookup.

The implementation works together with the Symbol Table module, which stores and manages information about declared symbols.

## 2. Main Responsibilities

The Scope Management module performs the following tasks:

- Creates and manages the global scope.
- Creates new scopes when entering functions or blocks.
- Exits scopes when leaving functions or blocks.
- Stores declared symbols in their respective scopes.
- Searches for variables in the current scope.
- Searches parent scopes when a variable is not found locally.
- Supports variable shadowing.
- Prevents duplicate declarations within the same scope.

## 3. Implementation Structure

The implementation contains two main classes:

### 3.1 Scope Class

The Scope class represents an individual scope in a Zara program.

Each scope contains:

- A name identifying the scope.
- A reference to its parent scope.
- Its own SymbolTable instance.

The class provides the following methods:

| Method | Description |
|---|---|
| define(symbol) | Inserts a symbol into the current scope. |
| lookup_local(name) | Searches for a symbol only in the current scope. |
| get_symbols() | Returns all symbols declared in the current scope. |

### 3.2 ScopeManager Class

The ScopeManager class manages the different scopes using a stack.

It maintains the global scope and keeps track of the currently active scope.

The class provides the following methods:

| Method | Description |
|---|---|
| current_scope() | Returns the currently active scope. |
| enter_scope(name) | Creates and enters a new child scope. |
| exit_scope() | Exits the current scope. |
| define(symbol) | Defines a symbol in the current scope. |
| lookup(name) | Searches for a symbol in the current and parent scopes. |

## 4. Scope Management

The implementation uses a stack to manage nested scopes.

The global scope is created when the ScopeManager is initialized.

When a new function or block is entered, a child scope is created and added to the stack.

When the function or block is exited, its scope is removed from the active stack.

The global scope cannot be exited.

## 5. Variable Lookup

Variable lookup follows a hierarchical search process.

The ScopeManager first searches the current scope.

If the variable is not found, it searches the parent scope. This process continues until the variable is found or there are no more parent scopes.

If the variable does not exist in any accessible scope, the lookup method returns None.

This allows local scopes to access variables declared in their parent scopes.

## 6. Variable Shadowing

Variable shadowing occurs when a variable declared in a local scope has the same name as a variable in a parent scope.

The implementation allows this because each scope has its own SymbolTable.

When a variable is accessed, the local declaration takes priority over the parent declaration.

After exiting the local scope, the parent variable becomes accessible again.

Duplicate declarations within the same scope are rejected by the SymbolTable.

## 7. Integration with the Symbol Table

The Scope Management module integrates with:

`src/symbol_table/symbol_table.py`

The Symbol Table module provides the following components:

- Symbol
- SymbolTable
- SymbolTableError
- DataType
- Kind

Each Scope object creates its own SymbolTable instance.

The ScopeManager uses the SymbolTable methods to insert, check, and retrieve symbols.

The Symbol object contains information such as:

- Variable name.
- Symbol kind.
- Data type.
- Value.
- Scope name.
- Declaration line.

The ScopeManager assigns the current scope name to a symbol before inserting it into the SymbolTable.

This separation allows the SymbolTable to manage individual declarations while the ScopeManager handles scope relationships and visibility.

## 8. Testing

Unit tests for the Scope Management module are located in:

`tests/test_semantic.py`

The tests verify:

1. Global variable lookup.
2. Local variable lookup.
3. Parent scope lookup.
4. Variable shadowing.
5. Nested scope lookup.
6. Handling of missing variables.
7. Scope exit.
8. Prevention of exiting the global scope.
9. Duplicate declaration handling.
10. Retrieving all symbols in a scope.

### Running the Tests

From the root directory of the project, execute:

```bash
python -m unittest tests.test_semantic -v
```

### Test Results

All 10 unit tests passed successfully.

This confirms that the implemented scope management functionality works as expected with the shared Symbol Table.

## 9. Files Modified

| File | Purpose |
|---|---|
| src/semantic/scope_manager.py | Implements scope creation, management, and variable lookup. |
| tests/test_semantic.py | Contains unit tests for scope management. |
| src/symbol_table/symbol_table.py | Provides the shared Symbol and SymbolTable implementation used by the Scope Manager. |

## 10. Conclusion

The Scope Management module provides a structured way of handling variable visibility and nested scopes in the Zara programming language.

It supports global and local scopes, parent scope lookup, variable shadowing, scope entry and exit, and duplicate declaration prevention.

Its integration with the Symbol Table provides a foundation for semantic analysis in the Zara compiler.

## 11. Semantic Analyzer Visitor

`src/semantic/type_checker.py` provides the base `SemanticAnalyzer` visitor
for AST nodes produced by the recursive-descent and bottom-up parsers. Call
`analyze(program)` to traverse a program. The default visitor recursively walks
AST-valued fields and lists, and ignores tokens and scalar values.

Subclasses can implement methods such as `visit_VarDecl(node)` to add
node-specific behavior. A node-specific method controls traversal of that node;
call `self.generic_visit(node)` to continue walking its children.

The base class provides traversal only; it does not yet perform type or
declaration checks.

## 12. Semantic Errors

`src/semantic/errors.py` defines `SemanticError` and typed subclasses for
type mismatches, undeclared symbols, and redeclarations. Each error stores its
message and source line, with an optional column. `ErrorReporter.semantic_error`
converts these exceptions into collected semantic diagnostics while preserving
the concrete error type and source location.
