import subprocess
import sys
import unittest
from pathlib import Path

from src.lexer.lexer import Lexer
from src.parser.recursive_descent import Parser
from src.oop.class_report import (
    build_class_table,
    format_class,
    format_class_report,
    format_hierarchy,
)

ROOT = Path(__file__).resolve().parent.parent


def table_for(source):
    return build_class_table(Parser(Lexer(source).tokenize()).parse())


def sample_table(name):
    return table_for((ROOT / "samples" / "valid" / f"{name}.zara").read_text(encoding="utf-8"))


class TestBuildClassTable(unittest.TestCase):

    def test_registers_classes_in_declaration_order(self):
        table = sample_table("week09_class_hierarchy")
        self.assertEqual(list(table.classes), ["Vehicle", "Car", "SportsCar"])

    def test_functions_and_variables_are_not_classes(self):
        table = table_for("int g = 1; func void main() { } class A { }")
        self.assertEqual(list(table.classes), ["A"])

    def test_program_without_classes(self):
        table = table_for("func void main() { }")
        self.assertEqual(format_class_report(table), "(no classes declared)")


class TestHierarchy(unittest.TestCase):

    def test_chain_is_indented_by_depth(self):
        text = format_hierarchy(sample_table("week09_class_hierarchy"))
        self.assertEqual(text.splitlines(), [
            "Class hierarchy:", "  Vehicle", "    Car", "      SportsCar",
        ])

    def test_siblings_share_a_parent(self):
        text = format_hierarchy(sample_table("week09_inheritance_override"))
        self.assertEqual(text.splitlines(), [
            "Class hierarchy:", "  Animal", "    Dog", "    Bird",
        ])

    def test_unrelated_classes_are_separate_roots(self):
        text = format_hierarchy(table_for("class A { } class B { }"))
        self.assertEqual(text.splitlines(), ["Class hierarchy:", "  A", "  B"])


class TestClassDetails(unittest.TestCase):

    def test_object_sizes_grow_down_the_hierarchy(self):
        table = sample_table("week09_class_hierarchy")
        self.assertIn("object size: 8 bytes", format_class(table, "Vehicle"))
        self.assertIn("object size: 12 bytes", format_class(table, "Car"))
        self.assertIn("object size: 16 bytes", format_class(table, "SportsCar"))

    def test_header_names_the_parent(self):
        table = sample_table("week09_class_hierarchy")
        self.assertTrue(format_class(table, "Car").startswith("Class Car extends Vehicle"))
        self.assertTrue(format_class(table, "Vehicle").startswith("Class Vehicle   ("))

    def test_parent_fields_come_first_with_their_offsets(self):
        lines = format_class(sample_table("week09_class_hierarchy"), "SportsCar").splitlines()
        fields = [l for l in lines if "offset" in l]
        self.assertEqual([l.split()[0] for l in fields], ["speed", "wheels", "doors", "turboBoost"])
        self.assertEqual([l.split()[2] for l in fields], ["0", "4", "8", "12"])

    def test_inherited_fields_name_their_owner(self):
        text = format_class(sample_table("week09_class_hierarchy"), "SportsCar")
        self.assertIn("inherited from Vehicle", text)
        self.assertIn("inherited from Car", text)
        own = [l for l in text.splitlines() if l.strip().startswith("turboBoost")][0]
        self.assertNotIn("inherited", own)

    def test_inherited_methods_point_to_the_parent(self):
        text = format_class(sample_table("week09_class_hierarchy"), "SportsCar")
        line = [l for l in text.splitlines() if l.strip().startswith("travelTime")][0]
        self.assertIn("-> Vehicle.travelTime", line)
        self.assertTrue(line.endswith("inherited"))

    def test_overriding_method_points_to_the_child(self):
        text = format_class(sample_table("week09_inheritance_override"), "Dog")
        line = [l for l in text.splitlines() if l.strip().startswith("sound")][0]
        self.assertIn("-> Dog.sound", line)
        self.assertTrue(line.endswith("overrides Animal.sound"))

    def test_parent_method_not_overridden_is_marked_inherited(self):
        text = format_class(sample_table("week09_inheritance_override"), "Dog")
        line = [l for l in text.splitlines() if l.strip().startswith("describe")][0]
        self.assertIn("-> Animal.describe", line)

    def test_class_without_members(self):
        text = format_class(table_for("class Empty { }"), "Empty")
        self.assertIn("object size: 0 bytes", text)
        self.assertEqual(text.count("(none)"), 2)

    def test_no_line_has_trailing_spaces(self):
        report = format_class_report(sample_table("week09_inheritance_override"))
        for line in report.splitlines():
            self.assertEqual(line, line.rstrip())

    def test_report_has_one_block_per_class(self):
        report = format_class_report(sample_table("week09_class_hierarchy"))
        self.assertEqual(report.count("\nClass "), 3)


class TestMainOption(unittest.TestCase):

    def run_main(self, *arguments):
        return subprocess.run(
            [sys.executable, "-m", "src.main", *arguments],
            cwd=ROOT, capture_output=True, text=True, timeout=60,
        )

    def test_classes_option_prints_the_class_table(self):
        result = self.run_main("samples/valid/week09_class_hierarchy.zara", "--classes", "--no-optimize")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Class table:", result.stdout)
        self.assertIn("object size: 16 bytes", result.stdout)
        self.assertLess(result.stdout.index("Semantic analysis completed"),
                        result.stdout.index("Class table:"))

    def test_class_table_is_not_printed_by_default(self):
        result = self.run_main("samples/valid/week09_class_hierarchy.zara", "--no-optimize")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("Class table:", result.stdout)

    def test_invalid_program_stops_before_the_class_table(self):
        result = self.run_main("samples/invalid/week09_cyclic_inheritance.zara", "--classes", "--no-optimize")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Cyclic inheritance", result.stdout)
        self.assertNotIn("Class table:", result.stdout)

    def test_full_pipeline_runs_on_every_week9_sample(self):
        for name in ("week09_class_hierarchy", "week09_inheritance_override", "week09_objects_and_calls"):
            with self.subTest(sample=name):
                result = self.run_main(f"samples/valid/{name}.zara")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("Optimized TAC generation completed.", result.stdout)


if __name__ == "__main__":
    unittest.main()