import unittest

from src.codegen.assembly_gen import (
    AssemblyInstruction,
    CodeGenerator,
    LabelGenerator,
    RegisterAllocator,
    RegisterPool,
    TACCodeGenerator,
)
from src.ir.tac_generator import OperandKind, TACInstruction, TACOp, TACOperand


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


class TestTACCodeGenerator(unittest.TestCase):
    @staticmethod
    def operand(kind, value):
        return TACOperand(kind, value)

    def test_generates_arithmetic_comparisons_and_assignment(self):
        instructions = [
            TACInstruction(TACOp.ADD, self.operand(OperandKind.TEMP, "t0"),
                           self.operand(OperandKind.VAR, "a"), self.operand(OperandKind.VAR, "b")),
            TACInstruction(TACOp.SUB, self.operand(OperandKind.TEMP, "t1"),
                           self.operand(OperandKind.VAR, "a"), self.operand(OperandKind.VAR, "b")),
            TACInstruction(TACOp.MUL, self.operand(OperandKind.TEMP, "t2"),
                           self.operand(OperandKind.VAR, "a"), self.operand(OperandKind.VAR, "b")),
            TACInstruction(TACOp.DIV, self.operand(OperandKind.TEMP, "t3"),
                           self.operand(OperandKind.VAR, "a"), self.operand(OperandKind.VAR, "b")),
            TACInstruction(TACOp.GT, self.operand(OperandKind.TEMP, "t4"),
                           self.operand(OperandKind.VAR, "a"), self.operand(OperandKind.VAR, "b")),
            TACInstruction(TACOp.EQ, self.operand(OperandKind.TEMP, "t5"),
                           self.operand(OperandKind.VAR, "a"), self.operand(OperandKind.VAR, "b")),
            TACInstruction(TACOp.ASSIGN, self.operand(OperandKind.VAR, "result"),
                           self.operand(OperandKind.TEMP, "t5")),
        ]

        generator = TACCodeGenerator()
        generated = generator.generate(instructions)

        self.assertEqual(
            generated[0:4],
            [
                AssemblyInstruction("lw", ("$t0", "a")),
                AssemblyInstruction("lw", ("$t1", "b")),
                AssemblyInstruction("add", ("$t2", "$t0", "$t1")),
                AssemblyInstruction("sw", ("$t2", "t0")),
            ],
        )
        self.assertEqual(
            [item.mnemonic for item in generated if isinstance(item, AssemblyInstruction)
             and item.mnemonic not in ("lw", "sw")],
            ["add", "sub", "mul", "div", "sgt", "seq"],
        )
        last_load, last_store = generated[-2:]
        self.assertEqual(last_load.mnemonic, "lw")
        self.assertEqual(last_load.operands[1], "t5")
        self.assertEqual(last_store.mnemonic, "sw")
        self.assertEqual(last_store.operands[0], last_load.operands[0])
        self.assertEqual(last_store.operands[1], "result")

    def test_loads_integer_and_boolean_constants(self):
        instructions = [
            TACInstruction(
                TACOp.ADD,
                self.operand(OperandKind.TEMP, "t0"),
                self.operand(OperandKind.CONST, 12),
                self.operand(OperandKind.CONST, True),
            )
        ]

        lines = TACCodeGenerator().generate(instructions)

        self.assertEqual(
            [str(line) for line in lines],
            ["li $t0, 12", "li $t1, 1", "add $t2, $t0, $t1", "sw $t2, t0"],
        )

    def test_emits_global_constant_initializers_in_data_section(self):
        instructions = [
            TACInstruction(
                TACOp.ASSIGN,
                self.operand(OperandKind.VAR, "limit"),
                self.operand(OperandKind.CONST, 42),
            ),
            TACInstruction(
                TACOp.ADD,
                self.operand(OperandKind.TEMP, "t0"),
                self.operand(OperandKind.VAR, "limit"),
                self.operand(OperandKind.CONST, 1),
            ),
            TACInstruction(
                TACOp.ASSIGN,
                self.operand(OperandKind.VAR, "next_limit"),
                self.operand(OperandKind.TEMP, "t0"),
            ),
        ]

        lines = TACCodeGenerator().generate(instructions)

        self.assertEqual(
            lines[:3],
            [
                ".data",
                "limit: .word 42",
                ".text",
            ],
        )
        self.assertEqual(
            [line.mnemonic for line in lines[3:]],
            ["lw", "li", "add", "sw", "lw", "sw"],
        )

    def test_rejects_unsupported_tac_operations(self):
        instruction = TACInstruction(TACOp.LABEL, self.operand(OperandKind.LABEL, "L0"))

        with self.assertRaises(NotImplementedError):
            TACCodeGenerator().generate([instruction])


if __name__ == "__main__":
    unittest.main()
