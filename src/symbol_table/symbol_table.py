import math
from typing import Any

from symbol import DataType, Kind, RESERVED_WORDS, Symbol


# 3. SYMBOL TABLE ERROR


class SymbolTableError(Exception):
    pass


# 4. SYMBOL TABLE

class SymbolTable:

    def __init__(self):
        # Dictionary stores symbols using their names as keys
        self._table: dict[str, Symbol] = {}

    def __len__(self):
        return len(self._table)


    # ADD SYMBOL

    def insert(self, symbol: Symbol) -> Symbol:
        """Add a new symbol to the symbol table."""

        if not isinstance(symbol, Symbol):
            raise SymbolTableError("insert() expects a Symbol object")

        self._validate_declaration(symbol)

        if symbol.name in self._table:
            existing = self._table[symbol.name]
            raise SymbolTableError(
                f"'{symbol.name}' is already declared "
                f"(previous declaration at line {existing.line})"
            )

        if symbol.value is not None:
            symbol.value = self._check_value(symbol, symbol.value)

        self._table[symbol.name] = symbol

        return symbol


    # UPDATE SYMBOL VALUE

    def update(self, name: str, value: Any) -> Symbol:
        """Update the value of an existing variable or parameter."""

        symbol = self.lookup(name)

        if symbol.kind not in (Kind.VARIABLE, Kind.PARAMETER):
            raise SymbolTableError(
                f"Cannot assign a value to {symbol.kind.value} '{name}'"
            )

        checked_value = self._check_value(symbol, value)
        symbol.value = checked_value

        return symbol


    # SEARCH SYMBOL


    def contains(self, name: str) -> bool:
        """Check whether a symbol exists in the table."""

        return name in self._table


    # RETRIEVE SYMBOL


    def lookup(self, name: str) -> Symbol:
        """Retrieve a symbol using its name."""

        if name not in self._table:
            raise SymbolTableError(
                f"'{name}' is not declared"
            )

        return self._table[name]


    # GET ALL SYMBOLS


    def get_all(self) -> list[Symbol]:
        """Return all symbols stored in the table."""