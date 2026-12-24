import unittest

from src.codegen.assembly_gen import (
    AssemblyInstruction,
    CodeGenerator,
    LabelGenerator,
    RegisterAllocator,
    RegisterPool,
    TACCodeGenerator,
    sanitize_label,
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
        instruction = TACInstruction("UNSUPPORTED_OP", self.operand(OperandKind.LABEL, "L0"))

        with self.assertRaises(NotImplementedError):
            TACCodeGenerator().generate([instruction])


class TestCallingConventionMixin(unittest.TestCase):
    @staticmethod
    def _var(name: str) -> TACOperand:
        return TACOperand(OperandKind.VAR, name)

    @staticmethod
    def _temp(name: str) -> TACOperand:
        return TACOperand(OperandKind.TEMP, name)

    @staticmethod
    def _const(val) -> TACOperand:
        return TACOperand(OperandKind.CONST, val)

    @staticmethod
    def _func(name: str) -> TACOperand:
        return TACOperand(OperandKind.FUNC, name)

    @staticmethod
    def _label(name: str) -> TACOperand:
        return TACOperand(OperandKind.LABEL, name)

    def _asm(self, instructions) -> str:
        gen = TACCodeGenerator()
        gen.generate(instructions)
        return "\n".join(gen.get_code())

    def test_function_prologue_epilogue_and_callee_saved(self):
        tac = [
            TACInstruction(TACOp.FUNC_BEGIN, arg1=self._func("add_two")),
            TACInstruction(TACOp.PARAM_DECL, result=self._var("a")),
            TACInstruction(TACOp.PARAM_DECL, result=self._var("b")),
            TACInstruction(TACOp.ADD, result=self._temp("t0"), arg1=self._var("a"), arg2=self._var("b")),
            TACInstruction(TACOp.RETURN, arg1=self._temp("t0")),
            TACInstruction(TACOp.FUNC_END, arg1=self._func("add_two")),
        ]
        asm = self._asm(tac)

        self.assertIn("add_two:", asm)
        self.assertIn("sw $ra, 0($fp)", asm)
        self.assertIn("sw $t9, 4($fp)", asm)
        self.assertIn("sw $s0, 0($sp)", asm)
        self.assertIn("lw $s0, 0($sp)", asm)
        self.assertIn("j add_two__epilogue", asm)
        self.assertIn("jr $ra", asm)

    def test_param_and_call_register_and_stack_args(self):
        tac = [
            TACInstruction(TACOp.FUNC_BEGIN, arg1=self._func("caller")),
            TACInstruction(TACOp.PARAM, arg1=self._const(1)),
            TACInstruction(TACOp.PARAM, arg1=self._const(2)),
            TACInstruction(TACOp.PARAM, arg1=self._const(3)),
            TACInstruction(TACOp.PARAM, arg1=self._const(4)),
            TACInstruction(TACOp.PARAM, arg1=self._const(5)),
            TACInstruction(TACOp.PARAM, arg1=self._const(6)),
            TACInstruction(TACOp.CALL, result=self._temp("t0"), arg1=self._func("sum6"), arg2=self._const(6)),
            TACInstruction(TACOp.RETURN, arg1=self._temp("t0")),
            TACInstruction(TACOp.FUNC_END, arg1=self._func("caller")),
            TACInstruction(TACOp.FUNC_BEGIN, arg1=self._func("sum6")),
            TACInstruction(TACOp.PARAM_DECL, result=self._var("p0")),
            TACInstruction(TACOp.PARAM_DECL, result=self._var("p1")),
            TACInstruction(TACOp.PARAM_DECL, result=self._var("p2")),
            TACInstruction(TACOp.PARAM_DECL, result=self._var("p3")),
            TACInstruction(TACOp.PARAM_DECL, result=self._var("p4")),
            TACInstruction(TACOp.PARAM_DECL, result=self._var("p5")),
            TACInstruction(TACOp.RETURN, arg1=self._var("p4")),
            TACInstruction(TACOp.FUNC_END, arg1=self._func("sum6")),
        ]
        asm = self._asm(tac)

        self.assertIn("li $a0, 1", asm)
        self.assertIn("li $a1, 2", asm)
        self.assertIn("li $a2, 3", asm)
        self.assertIn("li $a3, 4", asm)
        self.assertIn("addi $sp, $sp, -8", asm)
        self.assertIn("sw $t0, 0($sp)", asm)
        self.assertIn("sw $t0, 4($sp)", asm)
        self.assertIn("jal sum6", asm)
        self.assertIn("addi $sp, $sp, 8", asm)
        self.assertIn("lw $t0, 8($fp)", asm)
        self.assertIn("lw $t0, 12($fp)", asm)

    def test_week9_method_and_constructor_calls(self):
        tac = [
            TACInstruction(TACOp.CLASS_BEGIN, arg1=self._func("Point")),
            TACInstruction(TACOp.FUNC_BEGIN, arg1=self._func("Point.Point")),
            TACInstruction(TACOp.PARAM_DECL, result=self._var("self")),
            TACInstruction(TACOp.PARAM_DECL, result=self._var("x")),
            TACInstruction(TACOp.FUNC_END, arg1=self._func("Point.Point")),
            TACInstruction(TACOp.FUNC_BEGIN, arg1=self._func("Point.getX")),
            TACInstruction(TACOp.PARAM_DECL, result=self._var("self")),
            TACInstruction(TACOp.RETURN, arg1=self._var("self")),
            TACInstruction(TACOp.FUNC_END, arg1=self._func("Point.getX")),
            TACInstruction(TACOp.CLASS_END, arg1=self._func("Point")),
            TACInstruction(TACOp.FUNC_BEGIN, arg1=self._func("main")),
            TACInstruction(TACOp.PARAM, arg1=self._var("p")),
            TACInstruction(TACOp.PARAM, arg1=self._const(10)),
            TACInstruction(TACOp.CALL, result=None, arg1=self._func("Point.Point"), arg2=self._const(2)),
            TACInstruction(TACOp.PARAM, arg1=self._var("p")),
            TACInstruction(TACOp.CALL, result=self._temp("t1"), arg1=self._func("Point.getX"), arg2=self._const(1)),
            TACInstruction(TACOp.RETURN, arg1=self._temp("t1")),
            TACInstruction(TACOp.FUNC_END, arg1=self._func("main")),
        ]
        asm = self._asm(tac)

        self.assertEqual(sanitize_label("Point.getX"), "Point__getX")
        self.assertIn("Point__Point:", asm)
        self.assertIn("Point__getX:", asm)
        self.assertIn("jal Point__Point", asm)
        self.assertIn("jal Point__getX", asm)
        self.assertIn("lw $a0,", asm)

    def test_recursive_call_preserves_caller_and_callee_saved_registers(self):
        tac = [
            TACInstruction(TACOp.FUNC_BEGIN, arg1=self._func("fact")),
            TACInstruction(TACOp.PARAM_DECL, result=self._var("n")),
            TACInstruction(TACOp.SUB, result=self._temp("t1"), arg1=self._var("n"), arg2=self._const(1)),
            TACInstruction(TACOp.PARAM, arg1=self._temp("t1")),
            TACInstruction(TACOp.CALL, result=self._temp("t2"), arg1=self._func("fact"), arg2=self._const(1)),
            TACInstruction(TACOp.MUL, result=self._temp("t3"), arg1=self._var("n"), arg2=self._temp("t2")),
            TACInstruction(TACOp.RETURN, arg1=self._temp("t3")),
            TACInstruction(TACOp.FUNC_END, arg1=self._func("fact")),
        ]
        asm = self._asm(tac)

        # Caller-saved $t0-$t3 saved/restored around recursive `jal fact`
        self.assertIn("addi $sp, $sp, -16", asm)
        self.assertIn("jal fact", asm)
        self.assertIn("addi $sp, $sp, 16", asm)
        # Callee-saved $s0-$s3 and $ra/$fp saved/restored
        self.assertIn("sw $ra, 0($fp)", asm)
        self.assertIn("lw $ra, 0($fp)", asm)
        self.assertIn("sw $s3, 12($sp)", asm)
        self.assertIn("lw $s3, 12($sp)", asm)




class TestWeek10EndToEndPipeline(unittest.TestCase):
    SAMPLES = (
        "week07_arithmetic",
        "week07_loops",
        "week07_functions",
        "week10_objects_inheritance",
    )

    def test_all_week10_targets_compile_and_verify(self):
        from pathlib import Path
        import subprocess
        import sys
        from src.codegen.verifier import verify_assembly

        for name in self.SAMPLES:
            src_path = Path("samples/valid") / f"{name}.zara"
            asm_path = Path("samples/valid") / f"{name}.asm"
            result = subprocess.run(
                [sys.executable, "-m", "src.main", str(src_path), "--asm-trace"],
                capture_output=True,
                text=True,
                env={"PYTHONPATH": "src;."},
                check=False,
            )
            self.assertEqual(result.returncode, 0, f"{name} failed:\n{result.stderr}\n{result.stdout}")
            self.assertTrue(asm_path.exists(), f"Missing generated {asm_path}")
            report = verify_assembly(asm_path.read_text(encoding="utf-8"))
            self.assertTrue(report.ok, f"Undefined labels in {name}.asm: {report.undefined_labels}")
            self.assertIn("PASS", report.format_report())


if __name__ == "__main__":
    unittest.main()
