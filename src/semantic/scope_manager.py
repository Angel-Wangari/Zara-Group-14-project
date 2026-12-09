
from src.symbol_table.symbol_table import (
    Symbol,
    SymbolTable,
    SymbolTableError
)


class Scope:
    """
    Represents a single scope in the Zara programming language.
    Each scope has its own symbol table and may have a parent scope.
    """

    def __init__(self, name="global", parent=None):
        self.name = name
        self.parent = parent
        self.symbol_table = SymbolTable()

    def define(self, symbol):
        """Add a Symbol object to the current scope."""
        if not isinstance(symbol, Symbol):
            raise SymbolTableError("define() expects a Symbol object")

        symbol.scope = self.name
        return self.symbol_table.insert(symbol)

    def lookup_local(self, name):
        """Search only the current scope."""
        if self.symbol_table.contains(name):
            return self.symbol_table.lookup(name)

        return None

    def get_symbols(self):
        """Return all symbols declared in this scope."""
        return self.symbol_table.get_all()


class ScopeManager:
    """
    Manages nested scopes using a stack.
    """

    def __init__(self):
        self.global_scope = Scope("global")
        self.scope_stack = [self.global_scope]

    def current_scope(self):
        """Return the active scope."""
        return self.scope_stack[-1]

    def enter_scope(self, name):
        """Create and enter a new child scope."""
        parent = self.current_scope()
        new_scope = Scope(name, parent)
        self.scope_stack.append(new_scope)
        return new_scope

    def exit_scope(self):
        """Exit the current scope."""
        if len(self.scope_stack) == 1:
            raise RuntimeError("Cannot exit the global scope.")

        return self.scope_stack.pop()

    def define(self, symbol):
        """Define a symbol in the current scope."""
        return self.current_scope().define(symbol)

    def lookup(self, name):
        """Search current scope, then parent scopes."""
        scope = self.current_scope()

        while scope is not None:
            symbol = scope.lookup_local(name)

            if symbol is not None:
                return symbol

            scope = scope.parent

        return None
