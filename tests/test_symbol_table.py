import unittest

from src.symbol_table.symbol import DataType, Kind, Symbol
from src.symbol_table.symbol_table import SymbolTable, SymbolTableError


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

    def test_16_insert_rejects_non_symbol_object(self):
        with self.assertRaisesRegex(SymbolTableError, "expects a Symbol"):
            self.table.insert("count")

    def test_17_insert_rejects_empty_and_invalid_names(self):
        with self.assertRaisesRegex(SymbolTableError, "cannot be empty"):
            self.table.insert(Symbol("", Kind.VARIABLE, DataType.INTEGER))

        with self.assertRaisesRegex(SymbolTableError, "Invalid identifier"):
            self.table.insert(Symbol("123count", Kind.VARIABLE, DataType.INTEGER))

    def test_18_insert_rejects_variable_without_type(self):
        with self.assertRaisesRegex(SymbolTableError, "requires a data type"):
            self.table.insert(Symbol("count", Kind.VARIABLE))

    def test_19_insert_rejects_invalid_array_declaration(self):
        cases = (
            Symbol("a", Kind.VARIABLE, DataType.ARRAY, value=[1], size=0, element_type=DataType.INTEGER),
            Symbol("b", Kind.VARIABLE, DataType.ARRAY, value=[1], size=1),
        )
        for symbol in cases:
            with self.subTest(symbol=symbol.name):
                with self.assertRaises(SymbolTableError):
                    self.table.insert(symbol)

    def test_20_insert_rejects_boolean_integer_and_invalid_initial_values(self):
        with self.assertRaisesRegex(SymbolTableError, "Type mismatch"):
            self.table.insert(Symbol("count", Kind.VARIABLE, DataType.INTEGER, value=True))

        with self.assertRaisesRegex(SymbolTableError, "Type mismatch"):
            self.table.insert(Symbol("title", Kind.VARIABLE, DataType.STRING, value=42))

    def test_21_update_rejects_unknown_name(self):
        with self.assertRaisesRegex(SymbolTableError, "is not declared"):
            self.table.update("missing", 10)

    def test_22_update_rejects_boolean_for_integer(self):
        self.table.insert(Symbol("count", Kind.VARIABLE, DataType.INTEGER, value=10))
        with self.assertRaisesRegex(SymbolTableError, "Type mismatch"):
            self.table.update("count", True)
        self.assertEqual(self.table.lookup("count").value, 10)

    def test_23_update_parameter_and_float_values(self):
        self.table.insert(Symbol("amount", Kind.PARAMETER, DataType.FLOAT, value=1.5))
        updated = self.table.update("amount", 2)
        self.assertEqual(updated.value, 2.0)
        self.assertIsInstance(updated.value, float)

    def test_24_collection_tuple_values_are_normalized(self):
        self.table.insert(Symbol(
            "scores", Kind.VARIABLE, DataType.ARRAY,
            value=(90, 85), element_type=DataType.INTEGER, size=2
        ))
        self.table.insert(Symbol(
            "history", Kind.VARIABLE, DataType.STACK,
            value=("login", "logout"), element_type=DataType.STRING
        ))

        self.assertEqual(self.table.lookup("scores").value, [90, 85])
        self.assertEqual(self.table.lookup("history").value, ["login", "logout"])

    def test_25_failed_insert_does_not_change_table_size(self):
        with self.assertRaises(SymbolTableError):
            self.table.insert(Symbol("while", Kind.VARIABLE, DataType.INTEGER))
        self.assertEqual(len(self.table), 0)

    def test_26_float_rejects_nan_and_infinity(self):
        for bad_value in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=bad_value):
                with self.assertRaises(SymbolTableError):
                    self.table.insert(Symbol("value", Kind.VARIABLE, DataType.FLOAT, value=bad_value))

    def test_27_non_variable_kind_cannot_hold_initial_value(self):
        for kind in (Kind.FUNCTION, Kind.METHOD, Kind.CLASS):
            with self.subTest(kind=kind):
                with self.assertRaisesRegex(SymbolTableError, "cannot hold a value"):
                    self.table.insert(Symbol("blocked", kind, DataType.INTEGER, value=1))


if __name__ == "__main__":
    unittest.main()
