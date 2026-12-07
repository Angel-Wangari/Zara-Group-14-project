
class Scope:
    """
    Represents a single scope in the Zara programming language.
    """

    def __init__(self, name="global", parent=None):
        self.name = name
        self.parent = parent
        self.symbols = {}

    def define(self, name, symbol):
        """Add a symbol to the current scope."""

        if name in self.symbols:
            raise ValueError(
                f"Variable '{name}' is already declared "
                f"in scope '{self.name}'."
            )

        self.symbols[name] = symbol

    def lookup_local(self, name):
        """Search only the current scope."""
        return self.symbols.get(name)

    def get_symbols(self):
        """Return all symbols declared in this scope."""
        return self.symbols.copy()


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

    def define(self, name, symbol):
        """Define a symbol in the current scope."""
        self.current_scope().define(name, symbol)

    def lookup(self, name):
        """Search current scope, then parent scopes."""
        scope = self.current_scope()

        while scope is not None:
            symbol = scope.lookup_local(name)

            if symbol is not None:
                return symbol

            scope = scope.parent

        return None
