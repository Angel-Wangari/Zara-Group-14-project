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

    def test_scope_local_search_does_not_search_parent(self):
        self.manager.define(self.create_symbol("globalOnly"))
        self.manager.enter_scope("function")

        local = self.manager.current_scope().lookup_local("globalOnly")

        self.assertIsNone(local)

    def test_scope_local_search_finds_current_scope_symbol(self):
        self.manager.enter_scope("function")
        symbol = self.create_symbol("localOnly", DataType.STRING)
        self.manager.define(symbol)

        found = self.manager.current_scope().lookup_local("localOnly")

        self.assertIs(found, symbol)

    def test_define_rejects_non_symbol_object(self):
        with self.assertRaisesRegex(SymbolTableError, "define\\(\\) expects a Symbol"):
            self.manager.define("not-a-symbol")

    def test_duplicate_declaration_is_rejected_in_nested_scope(self):
        self.manager.enter_scope("function")
        self.manager.define(self.create_symbol("value"))

        with self.assertRaisesRegex(SymbolTableError, "already declared"):
            self.manager.define(self.create_symbol("value", DataType.FLOAT))

    def test_shadowed_symbol_is_restored_after_scope_exit(self):
        global_value = self.create_symbol("value", DataType.INTEGER)
        self.manager.define(global_value)

        self.manager.enter_scope("function")
        local_value = self.create_symbol("value", DataType.STRING)
        self.manager.define(local_value)

        self.assertIs(self.manager.lookup("value"), local_value)
        self.manager.exit_scope()
        self.assertIs(self.manager.lookup("value"), global_value)

    def test_nested_scope_lookup_checks_nearest_parent_first(self):
        outer = self.create_symbol("shared", DataType.INTEGER)
        self.manager.enter_scope("outer")
        self.manager.define(outer)

        self.manager.enter_scope("inner")

        self.assertIs(self.manager.lookup("shared"), outer)
        self.assertEqual(self.manager.current_scope().name, "inner")

    def test_enter_and_exit_nested_scope_returns_to_global(self):
        self.manager.enter_scope("outer")
        self.manager.enter_scope("inner")
        self.assertEqual(self.manager.exit_scope().name, "inner")
        self.assertEqual(self.manager.exit_scope().name, "outer")
        self.assertEqual(self.manager.current_scope().name, "global")

    def test_symbol_scope_label_matches_defining_scope(self):
        self.manager.enter_scope("calculate")
        symbol = self.manager.define(self.create_symbol("salary", DataType.FLOAT))

        self.assertEqual(symbol.scope, "calculate")


if __name__ == "__main__":
    unittest.main()
