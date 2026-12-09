import unittest

from symbol import DataType, Kind, Symbol
from symbol_table import SymbolTable, SymbolTableError


def build_sample_table():
    """Build a symbol table representing the sample Zara declarations."""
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
            scope="global",
            line=7,
            params=[
                ("a", DataType.INTEGER),
                ("b", DataType.INTEGER),
            ],
        )
    )
    table.insert(
        Symbol("a", Kind.PARAMETER, DataType.INTEGER, scope="add", line=7)
    )
    table.insert(
        Symbol("b", Kind.PARAMETER, DataType.INTEGER, scope="add", line=7)
    )
    table.insert(
        Symbol("total", Kind.VARIABLE, DataType.INTEGER, scope="add", line=8)
    )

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

    return table


class TestSymbolTable(unittest.TestCase):

    def setUp(self):
        self.table = SymbolTable()

    def test_01_insert_and_retrieve_integer(self):
        symbol = Symbol("count", Kind.VARIABLE, DataType.INTEGER, value=10)
        inserted = self.table.insert(symbol)
        self.assertIs(inserted, symbol)
        self.assertEqual(self.table.lookup("count").value, 10)

    def test_02_insert_float_converts_integer_to_float(self):
        self.table.insert(
            Symbol("price", Kind.VARIABLE, DataType.FLOAT, value=12)
        )
        self.assertEqual(self.table.lookup("price").value, 12.0)
        self.assertIsInstance(self.table.lookup("price").value, float)

    def test_03_insert_string(self):
        self.table.insert(
            Symbol("title", Kind.VARIABLE, DataType.STRING, value="Zara")
        )
        self.assertEqual(self.table.lookup("title").value, "Zara")

    def test_04_insert_array_with_valid_size_and_elements(self):
        self.table.insert(
            Symbol(
                "scores",
                Kind.VARIABLE,
                DataType.ARRAY,
                value=[90, 85, 70],
                element_type=DataType.INTEGER,
                size=3,
            )
        )
        self.assertEqual(self.table.lookup("scores").value, [90, 85, 70])

    def test_05_insert_stack_without_initial_value(self):
        self.table.insert(
            Symbol(
                "history",
                Kind.VARIABLE,
                DataType.STACK,
                element_type=DataType.STRING,
            )
        )
        self.assertIsNone(self.table.lookup("history").value)

    def test_06_update_existing_variable(self):
        self.table.insert(
            Symbol("count", Kind.VARIABLE, DataType.INTEGER, value=10)
        )
        updated = self.table.update("count", 11)
        self.assertEqual(updated.value, 11)

    def test_07_contains_returns_true_and_false(self):
        self.table.insert(Symbol("count", Kind.VARIABLE, DataType.INTEGER))
        self.assertTrue(self.table.contains("count"))
        self.assertFalse(self.table.contains("missing"))

    def test_08_lookup_unknown_name_raises_error(self):
        with self.assertRaisesRegex(SymbolTableError, "is not declared"):
            self.table.lookup("missing")

    def test_09_duplicate_declaration_is_rejected(self):
        self.table.insert(Symbol("count", Kind.VARIABLE, DataType.INTEGER))
        with self.assertRaisesRegex(SymbolTableError, "already declared"):
            self.table.insert(Symbol("count", Kind.VARIABLE, DataType.INTEGER))

    def test_10_reserved_word_is_rejected(self):
        with self.assertRaisesRegex(SymbolTableError, "reserved word"):
            self.table.insert(Symbol("while", Kind.VARIABLE, DataType.INTEGER))

    def test_11_wrong_scalar_type_is_rejected(self):
        self.table.insert(
            Symbol("count", Kind.VARIABLE, DataType.INTEGER, value=10)
        )
        with self.assertRaisesRegex(SymbolTableError, "Type mismatch"):
            self.table.update("count", "eleven")
        self.assertEqual(self.table.lookup("count").value, 10)

    def test_12_wrong_array_length_is_rejected(self):
        self.table.insert(
            Symbol(
                "scores",
                Kind.VARIABLE,
                DataType.ARRAY,
                value=[1, 2, 3],
                element_type=DataType.INTEGER,
                size=3,
            )
        )
        with self.assertRaisesRegex(SymbolTableError, "requires exactly 3"):
            self.table.update("scores", [1, 2])

    def test_13_function_cannot_be_assigned_a_value(self):
        self.table.insert(Symbol("add", Kind.FUNCTION, DataType.INTEGER))
        with self.assertRaisesRegex(SymbolTableError, "Cannot assign a value"):
            self.table.update("add", 5)

    def test_14_get_all_and_length(self):
        self.table.insert(Symbol("first", Kind.VARIABLE, DataType.INTEGER))
        self.table.insert(Symbol("second", Kind.VARIABLE, DataType.STRING))
        self.assertEqual(len(self.table), 2)
        self.assertEqual(
            [symbol.name for symbol in self.table.get_all()],
            ["first", "second"],
        )

    def test_15_sample_zara_program_declarations(self):
        table = build_sample_table()
        self.assertEqual(len(table), 12)
        self.assertTrue(table.contains("Student"))
        self.assertEqual(table.lookup("scores").type_label(), "array<integer>[5]")
        self.assertEqual(table.lookup("getName").kind, Kind.METHOD)
        self.assertEqual(table.lookup("a").scope, "add")


if __name__ == "__main__":
    unittest.main()
