import unittest

from src.codegen.assembly_gen import (
    AssemblyInstruction,
    CodeGenerator,
    LabelGenerator,
    RegisterAllocator,
    RegisterPool,
)


class TestMachineCodeBase(unittest.TestCase):
    def test_label_generator_starts_at_l1_and_resets(self):
        labels = LabelGenerator()

        self.assertEqual(labels.new_label(), "L1")
        self.assertEqual(labels.new_label(), "L2")

        labels.reset()
        self.assertEqual(labels.new_label(), "L1")

    def test_register_pool_allocates_and_reuses_t_registers(self):
        pool = RegisterPool()

        first = pool.allocate()
        second = pool.allocate()
        self.assertEqual(first, "$t0")
        self.assertEqual(second, "$t1")

        pool.free(first)
        self.assertIn("$t0", pool.available_registers)

        pool.reset()
        self.assertEqual(pool.available_registers, [f"$t{i}" for i in range(10)])

    def test_register_allocator_tracks_bindings(self):
        allocator = RegisterAllocator()
        register = allocator.allocate("t0")

        self.assertEqual(register, "$t0")
        self.assertEqual(allocator.get_register("t0"), "$t0")
        self.assertEqual(allocator.allocate("t0"), "$t0")

        allocator.free(register)
        self.assertIsNone(allocator.get_register("t0"))

    def test_emitter_formats_instructions_labels_and_directives(self):
        generator = CodeGenerator()
        self.assertEqual(generator.new_label(), "L1")

        instruction = generator.emit("li", "$t0", 42)
        generator.emit_label("L1")
        generator.emit_directive(".data")

        self.assertIsInstance(instruction, AssemblyInstruction)
        self.assertEqual(
            generator.get_code(),
            ["    li $t0, 42", "L1:", ".data"],
        )

    def test_reset_clears_output_and_helpers(self):
        generator = CodeGenerator()
        generator.allocate_register("value")
        generator.emit("move", "$t0", "$t1")
        generator.new_label()

        generator.reset()

        self.assertEqual(generator.get_code(), [])
        self.assertEqual(generator.new_label(), "L1")
        self.assertEqual(generator.allocate_register("value"), "$t0")


if __name__ == "__main__":
    unittest.main()
