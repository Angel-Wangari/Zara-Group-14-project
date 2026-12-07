
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional

# 1. DATA TYPES AND SYMBOL KINDS

class DataType(Enum):
    INTEGER = "integer"
    FLOAT = "float"
    STRING = "string"
    ARRAY = "array"
    STACK = "stack"


class Kind(Enum):
    VARIABLE = "variable"
    PARAMETER = "parameter"
    FUNCTION = "function"
    METHOD = "method"
    CLASS = "class"


# 2. SYMBOL OBJECT

@dataclass
class Symbol:
    name: str
    kind: Kind
    data_type: Optional[DataType] = None
    value: Any = None

    # Used by Array and Stack
    element_type: Optional[DataType] = None
    size: Optional[int] = None

    # Additional compiler information
    scope: str = "global"
    line: Optional[int] = None
    params: list = field(default_factory=list)
    parent_class: Optional[str] = None

    def __str__(self):
        data_type = (
            self.data_type.value if self.data_type else "-"
        )

        if self.data_type in (DataType.ARRAY, DataType.STACK):
            if self.element_type:
                data_type += f"<{self.element_type.value}>"

        if self.data_type == DataType.ARRAY:
            data_type += f"[{self.size}]"

        return (
            f"{self.name:<12} "
            f"{self.kind.value:<12} "
            f"{data_type:<18} "
            f"value={self.value!r:<14} "
            f"scope={self.scope} "
            f"line={self.line}"
        )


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

        return list(self._table.values())

    
    # VALIDATE DECLARATION
   

    @staticmethod
    def _validate_declaration(symbol: Symbol):

        if not isinstance(symbol.name, str) or not symbol.name.strip():
            raise SymbolTableError("Symbol name cannot be empty")

        if not isinstance(symbol.kind, Kind):
            raise SymbolTableError("Invalid symbol kind")

        if symbol.data_type is not None and not isinstance(
            symbol.data_type, DataType
        ):
            raise SymbolTableError("Invalid data type")

        if symbol.kind in (Kind.VARIABLE, Kind.PARAMETER):
            if symbol.data_type is None:
                raise SymbolTableError(
                    f"'{symbol.name}' requires a data type"
                )

        if symbol.data_type in (DataType.ARRAY, DataType.STACK):

            allowed_types = (
                DataType.INTEGER,
                DataType.FLOAT,
                DataType.STRING
            )

            if symbol.element_type not in allowed_types:
                raise SymbolTableError(
                    f"'{symbol.name}' requires a valid element type"
                )

        if symbol.data_type == DataType.ARRAY:

            if (
                not isinstance(symbol.size, int)
                or isinstance(symbol.size, bool)
                or symbol.size < 0
            ):
                raise SymbolTableError(
                    f"Array '{symbol.name}' requires a "
                    "non-negative integer size"
                )

    # CHECK SCALAR DATA TYPES
    

    @staticmethod
    def _scalar_ok(data_type: DataType, value: Any) -> bool:

        if data_type == DataType.INTEGER:
            return isinstance(value, int) and not isinstance(value, bool)

        if data_type == DataType.FLOAT:
            return isinstance(value, (int, float)) and not isinstance(value, bool)

        if data_type == DataType.STRING:
            return isinstance(value, str)

        return False

    
    # VALIDATE AND CONVERT VALUES
   
    def _check_value(self, symbol: Symbol, value: Any):

        data_type = symbol.data_type

        # Scalar variables
        if data_type in (
            DataType.INTEGER,
            DataType.FLOAT,
            DataType.STRING
        ):

            if not self._scalar_ok(data_type, value):
                raise SymbolTableError(
                    f"Type mismatch for '{symbol.name}': "
                    f"expected {data_type.value}, "
                    f"got {type(value).__name__}"
                )

            if data_type == DataType.FLOAT:
                return float(value)

            return value

        # Array and Stack values
        if data_type in (DataType.ARRAY, DataType.STACK):

            if not isinstance(value, (list, tuple)):
                raise SymbolTableError(
                    f"'{symbol.name}' expects a list or tuple "
                    f"of {symbol.element_type.value} values"
                )

            if (
                data_type == DataType.ARRAY
                and len(value) != symbol.size
            ):
                raise SymbolTableError(
                    f"Array '{symbol.name}' requires exactly "
                    f"{symbol.size} elements, got {len(value)}"
                )

            checked_values = []

            for item in value:

                if not self._scalar_ok(symbol.element_type, item):
                    raise SymbolTableError(
                        f"Invalid element {item!r} in '{symbol.name}': "
                        f"expected {symbol.element_type.value}"
                    )

                if symbol.element_type == DataType.FLOAT:
                    item = float(item)

                checked_values.append(item)

            return checked_values

        raise SymbolTableError(
            f"'{symbol.name}' cannot hold an assigned value"
        )

    
    # DISPLAY SYMBOL TABLE
   

    def display(self):

        print("\nZARA SYMBOL TABLE")
        print("-" * 85)

        if not self._table:
            print("No symbols declared.")
            return

        print(
            f"{'NAME':<12}"
            f"{'KIND':<12}"
            f"{'DATA TYPE':<18}"
            f"{'VALUE':<14}"
            f"SCOPE"
        )

        print("-" * 85)

        for symbol in self._table.values():
            print(symbol)

        print("-" * 85)
        print(f"Total symbols: {len(self)}")
