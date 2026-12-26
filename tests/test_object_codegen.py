import re
import unittest
from pathlib import Path

from src.lexer.lexer import Lexer
from src.parser.recursive_descent import Parser
from src.codegen.tac_codegen import TACCodeGenerator
from src.ir.tac_generator import OperandKind, TACInstruction, TACOp, TACOperand
from src.ir.zara_tac_generator import ZaraTACGenerator

SAMPLES = Path(__file__).resolve().parent.parent / "samples" / "valid"

POLYMORPHIC = """
class Animal {
    int legs = 4;
    func int sound() { return 1; }
}
class Dog extends Animal {
    int tricks = 3;
    func int sound() { return 2; }
}
func void main() {
    Animal pet = new Dog();
    int s = pet.sound();
}
"""


def compile_source(source: str):
    ast = Parser(Lexer(source).tokenize()).parse()
    tac_generator = ZaraTACGenerator()
    tac = tac_generator.generate(ast)
    generator = TACCodeGenerator(class_table=tac_generator.class_table)
    generator.generate(tac)
    return generator, generator.get_code()


def compile_sample(name: str):
    return compile_source((SAMPLES / f"{name}.zara").read_text(encoding="utf-8"))


def text(lines):
    return "\n".join(lines)


class TestClassDescriptors(unittest.TestCase):
    def setUp(self):
        self.generator, self.code = compile_sample("week10_objects_inheritance")
        self.asm = text(self.code)

    def test_one_descriptor_per_class(self):
        self.assertIn("class_Animal: .word 0, 4, Animal__sound, Animal__describe", self.asm)
        self.assertIn(
            "class_Dog: .word class_Animal, 8, Dog__sound, Animal__describe, Dog__score",
            self.asm,
        )

    def test_child_keeps_parent_slot_numbers(self):
        self.assertEqual(self.generator.method_slots("Animal"), ["sound", "describe"])
        self.assertEqual(
            self.generator.method_slots("Dog"), ["sound", "describe", "score"]
        )

    def test_override_replaces_entry_and_inherited_entry_points_to_parent(self):
        self.assertEqual(self.generator.method_entry_label("Dog", "sound"), "Dog__sound")
        self.assertEqual(
            self.generator.method_entry_label("Dog", "describe"), "Animal__describe"
        )

    def test_data_section_has_heap_and_single_data_text_pair(self):
        self.assertIn("heap_ptr: .word heap_start", self.asm)
        self.assertIn("heap_start: .space", self.asm)
        self.assertEqual(self.code.count(".data"), 1)
        self.assertEqual(self.code.count(".text"), 1)
        self.assertLess(self.code.index(".data"), self.code.index(".text"))

    def test_global_data_and_class_data_share_one_data_section(self):
        _, code = compile_source("int limit = 7;\nclass A { int x = 1; }\nfunc void main() { A a = new A(); }")
        self.assertEqual(code.count(".data"), 1)
        self.assertIn("limit: .word 7", code)
        self.assertTrue(any(line.startswith("class_A:") for line in code))


class TestObjectAllocation(unittest.TestCase):
    def setUp(self):
        _, self.code = compile_sample("week10_objects_inheritance")
        self.asm = text(self.code)

    def test_new_bumps_heap_and_stores_descriptor_pointer(self):
        self.assertIn("lw $t", self.asm)
        self.assertIn("heap_ptr", self.asm)
        self.assertIn("la $t", self.asm)
        self.assertRegex(self.asm, r"la \$t\d, class_Dog")
        self.assertRegex(self.asm, r"sw \$t\d, 0\(\$t\d\)\s+# class descriptor")

    def test_default_values_include_inherited_fields(self):
        dog = self.asm[self.asm.index("allocate Dog"):]
        dog = dog[: dog.index("sw $t", dog.index("tricks default")) + 1]
        self.assertRegex(dog, r"li \$t\d, 4\n\s+sw \$t\d, 0\(\$t\d\)\s+# legs default")
        self.assertRegex(dog, r"li \$t\d, 3\n\s+sw \$t\d, 4\(\$t\d\)\s+# tricks default")

    def test_object_block_includes_header_word(self):
        # Dog has 8 bytes of fields + 4 byte descriptor header = 12.
        self.assertRegex(self.asm, r"allocate Dog\n\s+li \$t\d, 12")

    def test_unknown_class_is_rejected(self):
        instruction = TACInstruction(
            TACOp.NEW,
            result=TACOperand(OperandKind.TEMP, "t0"),
            arg1=TACOperand(OperandKind.TYPE, "Ghost"),
        )
        generator = TACCodeGenerator()
        with self.assertRaises(ValueError):
            generator.generate([instruction])


class TestFieldAccess(unittest.TestCase):
    def test_field_store_uses_inherited_offset(self):
        _, code = compile_sample("week10_objects_inheritance")
        asm = text(code)
        # rex.legs = 6 -> offset 0, pet.legs = 5 -> offset 0
        self.assertRegex(asm, r"li \$t\d, 6\n\s+sw \$t\d, 0\(\$t\d\)")
        self.assertRegex(asm, r"li \$t\d, 5\n\s+sw \$t\d, 0\(\$t\d\)")

    def test_method_reads_field_through_self(self):
        _, code = compile_sample("week10_objects_inheritance")
        body = text(code)
        body = body[body.index("Animal__describe:"):]
        body = body[: body.index("Animal__describe__epilogue:")]
        self.assertIn("move $t0, $a0", body)
        self.assertRegex(body, r"lw \$t\d, 0\(\$t0\)")

    def test_child_field_offset_follows_parent_fields(self):
        _, code = compile_sample("week10_objects_inheritance")
        body = text(code)
        body = body[body.index("Dog__score:"):]
        body = body[: body.index("Dog__score__epilogue:")]
        self.assertRegex(body, r"lw \$t\d, 4\(\$t\d\)")  # tricks after legs

    def test_method_parameters_shift_after_self(self):
        _, code = compile_sample("week09_objects_and_calls")
        body = text(code)
        body = body[body.index("Account__deposit:"):]
        body = body[: body.index("Account__deposit__epilogue:")]
        self.assertIn("$a1", body)  # `amount` is the first declared parameter

    def test_named_field_is_resolved_to_offset(self):
        # `first.balance` is emitted by the TAC generator with a field name.
        _, code = compile_sample("week09_objects_and_calls")
        body = text(code)
        body = body[body.index("total:"):]
        body = body[: body.index("total__epilogue:")]
        self.assertRegex(body, r"lw \$t\d, 0\(\$t\d\)")


class TestMethodDispatch(unittest.TestCase):
    def test_method_calls_dispatch_through_vtable(self):
        _, code = compile_sample("week10_objects_inheritance")
        asm = text(code)
        self.assertIn("jalr", asm)
        self.assertRegex(asm, r"lw \$t\d, -4\(\$a0\)")
        self.assertNotIn("jal Dog__sound", asm)
        self.assertNotIn("jal Animal__sound", asm)

    def test_plain_function_calls_stay_static(self):
        _, code = compile_sample("week09_objects_and_calls")
        asm = text(code)
        self.assertIn("jal total", asm)

    def test_base_typed_variable_holding_subclass_uses_runtime_class(self):
        # Statically resolved to Animal.sound, dispatched through Dog's table.
        _, code = compile_source(POLYMORPHIC)
        asm = text(code)
        self.assertIn("class_Dog: .word class_Animal, 8, Dog__sound", asm)
        self.assertRegex(asm, r"vtable slot 0: sound")
        self.assertNotIn("jal Animal__sound", asm)

    def test_lowering_rejects_non_constant_field_initializer(self):
        ast = Parser(Lexer("class A { int x = 1; }").tokenize()).parse()
        tac_generator = ZaraTACGenerator()
        tac_generator.generate(ast)
        generator = TACCodeGenerator(class_table=tac_generator.class_table)
        bad = [
            TACInstruction(TACOp.CLASS_BEGIN, arg1=TACOperand(OperandKind.TYPE, "A")),
            TACInstruction(
                TACOp.ADD,
                result=TACOperand(OperandKind.TEMP, "t0"),
                arg1=TACOperand(OperandKind.CONST, 1),
                arg2=TACOperand(OperandKind.CONST, 2),
            ),
            TACInstruction(TACOp.CLASS_END, arg1=TACOperand(OperandKind.TYPE, "A")),
        ]
        with self.assertRaises(ValueError):
            generator.generate(bad)


class TestNoUndefinedLabels(unittest.TestCase):
    BRANCHES = {"jal", "b", "j", "beqz", "bnez", "la"}

    def labels_ok(self, code):
        defined = {line[:-1] for line in code if line.endswith(":")}
        defined |= {
            m.group(1) for line in code
            if (m := re.match(r"^(\w+):\s+\.", line))
        }
        used = set()
        for line in code:
            parts = line.strip().replace(",", " ").split()
            if parts and parts[0] in self.BRANCHES:
                used.add(parts[-1])
            if ".word" in line:
                used |= {
                    w for w in re.split(r"[,\s]+", line.split(".word")[1].strip())
                    if w and not re.fullmatch(r"-?\d+", w)
                }
        return used - defined

    def test_all_oop_samples_have_no_undefined_labels(self):
        for name in (
            "week09_class_hierarchy",
            "week09_inheritance_override",
            "week09_objects_and_calls",
            "week10_objects_inheritance",
        ):
            with self.subTest(sample=name):
                _, code = compile_sample(name)
                self.assertEqual(self.labels_ok(code), set())


if __name__ == "__main__":
    unittest.main()