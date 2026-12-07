
import unittest

from src.semantic.scope_manager import ScopeManager


class TestScopeManager(unittest.TestCase):

    def setUp(self):
        self.manager = ScopeManager()

    def test_global_variable_lookup(self):
        self.manager.define("age", "Integer")
        self.assertEqual(self.manager.lookup("age"), "Integer")

    def test_local_variable_lookup(self):
        self.manager.enter_scope("calculate")
        self.manager.define("salary", "Float")
        self.assertEqual(self.manager.lookup("salary"), "Float")

    def test_parent_scope_lookup(self):
        self.manager.define("name", "String")
        self.manager.enter_scope("calculate")
        self.assertEqual(self.manager.lookup("name"), "String")

    def test_variable_shadowing(self):
        self.manager.define("age", "Integer")
        self.manager.enter_scope("calculate")
        self.manager.define("age", "Float")

        self.assertEqual(self.manager.lookup("age"), "Float")

        self.manager.exit_scope()
        self.assertEqual(self.manager.lookup("age"), "Integer")

    def test_nested_scope_lookup(self):
        self.manager.define("name", "String")
        self.manager.enter_scope("function")
        self.manager.enter_scope("inner_block")
        self.assertEqual(self.manager.lookup("name"), "String")

    def test_missing_variable(self):
        self.assertIsNone(self.manager.lookup("unknown"))

    def test_scope_exit(self):
        self.manager.enter_scope("function")
        self.manager.exit_scope()
        self.assertEqual(self.manager.current_scope().name, "global")

    def test_cannot_exit_global_scope(self):
        with self.assertRaises(RuntimeError):
            self.manager.exit_scope()

    def test_duplicate_declaration(self):
        self.manager.define("age", "Integer")

        with self.assertRaises(ValueError):
            self.manager.define("age", "Float")

    def test_get_scope_symbols(self):
        self.manager.define("age", "Integer")
        self.manager.define("name", "String")

        symbols = self.manager.current_scope().get_symbols()

        self.assertEqual(symbols["age"], "Integer")
        self.assertEqual(symbols["name"], "String")


if __name__ == "__main__":
    unittest.main()
