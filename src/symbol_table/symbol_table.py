from typing import Any
import math

try:
    from .symbol import DataType, Kind, RESERVED_WORDS, Symbol
except ImportError:
    from symbol import DataType, Kind, RESERVED_WORDS, Symbol


# 3. SYMBOL TABLE ERROR


class SymbolTableError(Exception):
    pass


# 4. SYMBOL TABLE


class SymbolTable:

    def __init__(self):
        # Dictionary stores symbols using their names as keys
        self._table: dict[str, Symbol] = {}

    def __len__(self) -> int:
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

        return list(self._table.values())

    # VALIDATION & TYPE CHECKING HELPERS

    def _validate_declaration(self, symbol: Symbol) -> None:
        if not isinstance(symbol.name, str) or not symbol.name:
            raise SymbolTableError("Symbol name cannot be empty")

        if not symbol.name.isidentifier():
            raise SymbolTableError(
                f"Invalid identifier '{symbol.name}'"
            )

        if symbol.name in RESERVED_WORDS:
            raise SymbolTableError(
                f"'{symbol.name}' is a reserved word and cannot be used as an identifier"
            )

        if not isinstance(symbol.kind, Kind):
            raise SymbolTableError("Invalid symbol kind")

        if (
            symbol.kind in (Kind.VARIABLE, Kind.PARAMETER)
            and symbol.data_type is None
            and symbol.type_name is None
        ):
            raise SymbolTableError(
                f"Symbol '{symbol.name}' requires a data type"
            )

        if symbol.kind in (Kind.FUNCTION, Kind.METHOD, Kind.CLASS) and symbol.value is not None:
            raise SymbolTableError(
                f"{symbol.kind.value} '{symbol.name}' cannot hold a value"
            )

        if symbol.kind == Kind.CLASS:
            return

        if symbol.data_type is None and symbol.type_name is not None:
            return

        if not isinstance(symbol.data_type, DataType):
            raise SymbolTableError(
                f"Invalid data type for symbol '{symbol.name}'"
            )

        if symbol.data_type == DataType.ARRAY:
            if not isinstance(symbol.size, int) or isinstance(symbol.size, bool) or symbol.size <= 0:
                raise SymbolTableError(
                    f"Array '{symbol.name}' requires a positive integer size"
                )
            if not isinstance(symbol.element_type, DataType):
                raise SymbolTableError(
                    f"Array '{symbol.name}' requires a valid element type"
                )

        if symbol.data_type == DataType.STACK:
            if not isinstance(symbol.element_type, DataType):
                raise SymbolTableError(
                    f"Stack '{symbol.name}' requires a valid element type"
                )

    def _check_value(self, symbol: Symbol, value: Any) -> Any:
        dtype = symbol.data_type
        if dtype is None:
            return value

        if dtype == DataType.INTEGER:
            if isinstance(value, int) and not isinstance(value, bool):
                return value
            raise SymbolTableError(
                f"Type mismatch for '{symbol.name}': expected integer, got {type(value).__name__}"
            )

        if dtype == DataType.FLOAT:
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                try:
                    converted = float(value)
                except (OverflowError, ValueError):
                    raise SymbolTableError(
                        f"Float value for '{symbol.name}' is too large to convert to float"
                    )
                if not math.isfinite(converted):
                    raise SymbolTableError(
                        f"Float value for '{symbol.name}' must be a finite float"
                    )
                return converted
            raise SymbolTableError(
                f"Type mismatch for '{symbol.name}': expected float, got {type(value).__name__}"
            )

        if dtype == DataType.STRING:
            if isinstance(value, str):
                return value
            raise SymbolTableError(
                f"Type mismatch for '{symbol.name}': expected string, got {type(value).__name__}"
            )

        if dtype == DataType.ARRAY:
            if not isinstance(value, (list, tuple)):
                raise SymbolTableError(
                    f"Array '{symbol.name}' expects a list or tuple, got {type(value).__name__}"
                )
            if symbol.size is not None and len(value) != symbol.size:
                raise SymbolTableError(
                    f"Array '{symbol.name}' requires exactly {symbol.size} elements, got {len(value)}"
                )
            if symbol.element_type is not None:
                temp_elem = Symbol(
                    name=f"{symbol.name}[elem]",
                    kind=Kind.VARIABLE,
                    data_type=symbol.element_type,
                )
                return [self._check_value(temp_elem, item) for item in value]
            return list(value)

        if dtype == DataType.STACK:
            if isinstance(value, (list, tuple)):
                if symbol.element_type is None:
                    return list(value)
                temp_elem = Symbol(
                    name=f"{symbol.name}[item]",
                    kind=Kind.VARIABLE,
                    data_type=symbol.element_type,
                )
                return [self._check_value(temp_elem, item) for item in value]

            if symbol.element_type is not None:
                temp_elem = Symbol(
                    name=f"{symbol.name}[top]",
                    kind=Kind.VARIABLE,
                    data_type=symbol.element_type,
                )
                return self._check_value(temp_elem, value)
            return value

        return value
