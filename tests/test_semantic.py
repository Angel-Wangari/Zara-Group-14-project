
import unittest

from src.semantic.scope_manager import ScopeManager
from src.symbol_table.symbol_table import (
    Symbol,
    Kind,
    DataType,
    SymbolTableError
)


class TestScopeManager(unittest.TestCase):

    def setUp(self):
        self.manager = ScopeManager()

    def create_symbol(self, name, data_type=DataType.INTEGER):
        return Symbol(
            name=name,
            kind=Kind.VARIABLE,
            data_type=data_type
        )

    def test_global_variable_lookup(self):
        symbol = self.create_symbol("age")
        self.manager.define(symbol)

        result = self.manager.lookup("age")

        self.assertIs(result, symbol)

    def test_local_variable_lookup(self):
        self.manager.enter_scope("calculate")

        symbol = self.create_symbol("salary", DataType.FLOAT)
        self.manager.define(symbol)

        self.assertIs(self.manager.lookup("salary"), symbol)

    def test_parent_scope_lookup(self):
        symbol = self.create_symbol("name", DataType.STRING)
        self.manager.define(symbol)

        self.manager.enter_scope("calculate")

        self.assertIs(self.manager.lookup("name"), symbol)

    def test_variable_shadowing(self):
        global_symbol = self.create_symbol("age")
        self.manager.define(global_symbol)

        self.manager.enter_scope("calculate")

        local_symbol = self.create_symbol("age", DataType.FLOAT)
        self.manager.define(local_symbol)

        self.assertIs(self.manager.lookup("age"), local_symbol)

        self.manager.exit_scope()

        self.assertIs(self.manager.lookup("age"), global_symbol)

    def test_nested_scope_lookup(self):
        symbol = self.create_symbol("name", DataType.STRING)
        self.manager.define(symbol)

        self.manager.enter_scope("function")
        self.manager.enter_scope("inner_block")

        self.assertIs(self.manager.lookup("name"), symbol)

    def test_missing_variable(self):
        self.assertIsNone(self.manager.lookup("unknown"))

    def test_scope_exit(self):
        self.manager.enter_scope("function")
        self.manager.exit_scope()

        self.assertEqual(
            self.manager.current_scope().name,
            "global"
        )

    def test_cannot_exit_global_scope(self):
        with self.assertRaises(RuntimeError):
            self.manager.exit_scope()

    def test_duplicate_declaration(self):
        self.manager.define(self.create_symbol("age"))

        with self.assertRaises(SymbolTableError):
            self.manager.define(
                self.create_symbol("age", DataType.FLOAT)
            )

    def test_get_scope_symbols(self):
        self.manager.define(self.create_symbol("age"))
        self.manager.define(
            self.create_symbol("name", DataType.STRING)
        )

        symbols = self.manager.current_scope().get_symbols()

        self.assertEqual(len(symbols), 2)
        self.assertEqual(
            [symbol.name for symbol in symbols],
            ["age", "name"]
        )


if __name__ == "__main__":
    unittest.main()
