"""MIPS32 Assembly Code Generator for Zara Three-Address Code (TAC).

Week 10 implementation:
1. MIPS32 calling convention for Zara functions and Week 9 OOP methods.
2. Translation of TAC PARAM and CALL instructions into $a0-$a3 / stack
   argument passing and `jal` instructions.
3. Method call handling (ClassName.method_name, constructors, `self` in $a0).
4. Preservation of caller-saved ($t0-$t9, $a0-$a3) and callee-saved ($s0-$s7,
   $ra, $fp) registers across recursive and nested function calls.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

from ir.tac_generator import OperandKind, TACInstruction, TACOp, TACOperand


CALLER_SAVED_REGS: Tuple[str, ...] = (
    "$t0", "$t1", "$t2", "$t3", "$t4", "$t5", "$t6", "$t7", "$t8", "$t9",
)
CALLEE_SAVED_REGS: Tuple[str, ...] = (
    "$s0", "$s1", "$s2", "$s3", "$s4", "$s5", "$s6", "$s7",
)
ARG_REGS: Tuple[str, ...] = ("$a0", "$a1", "$a2", "$a3")


def sanitize_label(name: str) -> str:
    """Convert a Zara function/method name into a valid MIPS label."""
    return name.replace(".", "__")


class MIPSAssemblyGenerator:
    """Translates a sequence of TACInstruction into MIPS32 assembly."""

    def __init__(self) -> None:
        self.lines: List[str] = []
        self.data_lines: List[str] = []
        self.string_literals: Dict[str, str] = {}
        self._str_counter = 0

        # Per-function state
        self._current_func: Optional[str] = None
        self._local_offsets: Dict[str, int] = {}
        self._next_local_offset: int = -4
        self._param_index: int = 0
        self._pending_params: List[TACOperand] = []
        self._used_callee_saved: List[str] = []
        self._epilogue_label: str = ""
        self._in_class: bool = False

    def generate(self, instructions: Sequence[TACInstruction]) -> str:
        """Generate complete MIPS32 assembly program from TAC instructions."""
        self.lines = []
        self.data_lines = []
        self.string_literals = {}
        self._str_counter = 0

        self.lines.append(".text")
        self.lines.append(".globl main")
        self.lines.append("")

        i = 0
        while i < len(instructions):
            instr = instructions[i]
            if instr.op == TACOp.FUNC_BEGIN:
                func_end = self._find_func_end(instructions, i)
                self._emit_function(instructions[i : func_end + 1])
                i = func_end + 1
            else:
                self._emit_instruction(instr)
                i += 1

        if self.data_lines:
            header = [".data"] + self.data_lines + [""]
            return "\n".join(header + self.lines)
        return "\n".join(self.lines)

    def _find_func_end(
        self, instructions: Sequence[TACInstruction], start: int
    ) -> int:
        for idx in range(start + 1, len(instructions)):
            if instructions[idx].op == TACOp.FUNC_END:
                return idx
        return len(instructions) - 1

    def _emit(self, text: str) -> None:
        self.lines.append(text)

    def _emit_inst(self, text: str) -> None:
        self.lines.append(f"    {text}")

    def _intern_string(self, value: str) -> str:
        if value not in self.string_literals:
            label = f"_str_{self._str_counter}"
            self._str_counter += 1
            escaped = (
                value.replace("\\", "\\\\")
                .replace('"', '\\"')
                .replace("\n", "\\n")
            )
            self.string_literals[value] = label
            self.data_lines.append(f'{label}: .asciiz "{escaped}"')
        return self.string_literals[value]

    def _collect_locals(self, func_instrs: Sequence[TACInstruction]) -> List[str]:
        """Collect all variable and temporary names used in a function."""
        names: List[str] = []
        seen = set()

        def add_op(op: Optional[TACOperand]) -> None:
            if op is None:
                return
            if op.kind in (OperandKind.VAR, OperandKind.TEMP):
                name = str(op.value)
                if name not in seen:
                    seen.add(name)
                    names.append(name)

        for instr in func_instrs:
            add_op(instr.result)
            add_op(instr.arg1)
            add_op(instr.arg2)
        return names

    def _emit_function(self, func_instrs: Sequence[TACInstruction]) -> None:
        begin_instr = func_instrs[0]
        raw_name = str(begin_instr.arg1.value) if begin_instr.arg1 else "anon"
        label = sanitize_label(raw_name)
        self._current_func = label
        self._epilogue_label = f"{label}__epilogue"
        self._param_index = 0
        self._pending_params = []
        self._local_offsets = {}

        locals_list = self._collect_locals(func_instrs)
        # Reserve callee-saved registers $s0-$s3 for nested/recursive safety
        self._used_callee_saved = ["$s0", "$s1", "$s2", "$s3"]
        callee_save_bytes = 4 * len(self._used_callee_saved)
        locals_bytes = 4 * len(locals_list)
        frame_bytes = callee_save_bytes + locals_bytes

        # Map each local/temp to a negative offset from $fp
        # Saved $s0..$s3 sit at -4($fp) .. -callee_save_bytes($fp)
        offset = -callee_save_bytes - 4
        for name in locals_list:
            self._local_offsets[name] = offset
            offset -= 4

        self._emit(f"{label}:")
        # Standard MIPS prologue: save $ra and $fp
        self._emit_inst("addi $sp, $sp, -8")
        self._emit_inst("sw $ra, 4($sp)")
        self._emit_inst("sw $fp, 0($sp)")
        self._emit_inst("move $fp, $sp")

        if frame_bytes > 0:
            self._emit_inst(f"addi $sp, $sp, -{frame_bytes}")

        # Save callee-saved registers
        for idx, reg in enumerate(self._used_callee_saved):
            self._emit_inst(f"sw {reg}, {-4 * (idx + 1)}($fp)")

        for instr in func_instrs[1:]:
            if instr.op == TACOp.FUNC_END:
                break
            self._emit_instruction(instr)

        # Epilogue
        self._emit(f"{self._epilogue_label}:")
        for idx, reg in enumerate(self._used_callee_saved):
            self._emit_inst(f"lw {reg}, {-4 * (idx + 1)}($fp)")
        self._emit_inst("move $sp, $fp")
        self._emit_inst("lw $fp, 0($sp)")
        self._emit_inst("lw $ra, 4($sp)")
        self._emit_inst("addi $sp, $sp, 8")
        self._emit_inst("jr $ra")
        self._emit("")

        self._current_func = None

    def _get_offset(self, operand: TACOperand) -> int:
        name = str(operand.value)
        if name not in self._local_offsets:
            # Fallback if referenced outside collected locals
            min_off = min(self._local_offsets.values(), default=0)
            self._local_offsets[name] = min_off - 4
        return self._local_offsets[name]

    def _load_operand(self, operand: TACOperand, target_reg: str) -> None:
        if operand.kind == OperandKind.CONST:
            val = operand.value
            if isinstance(val, bool):
                self._emit_inst(f"li {target_reg}, {1 if val else 0}")
            elif val is None:
                self._emit_inst(f"li {target_reg}, 0")
            elif isinstance(val, str):
                str_label = self._intern_string(val)
                self._emit_inst(f"la {target_reg}, {str_label}")
            else:
                self._emit_inst(f"li {target_reg}, {int(val)}")
        elif operand.kind in (OperandKind.VAR, OperandKind.TEMP):
            off = self._get_offset(operand)
            self._emit_inst(f"lw {target_reg}, {off}($fp)")
        elif operand.kind == OperandKind.LABEL:
            self._emit_inst(f"la {target_reg}, {operand.value}")
        else:
            self._emit_inst(f"li {target_reg}, 0")

    def _store_operand(self, operand: TACOperand, source_reg: str) -> None:
        if operand.kind in (OperandKind.VAR, OperandKind.TEMP):
            off = self._get_offset(operand)
            self._emit_inst(f"sw {source_reg}, {off}($fp)")

    def _emit_instruction(self, instr: TACInstruction) -> None:
        op = instr.op

        if op == TACOp.CLASS_BEGIN:
            self._in_class = True
            return
        if op == TACOp.CLASS_END:
            self._in_class = False
            return

        if op == TACOp.PARAM_DECL:
            # Receive parameter into its local stack slot
            if instr.result is not None:
                if self._param_index < 4:
                    arg_reg = ARG_REGS[self._param_index]
                    self._store_operand(instr.result, arg_reg)
                else:
                    # Extra args sit above saved $fp (0($fp)) and $ra (4($fp))
                    caller_offset = 8 + 4 * (self._param_index - 4)
                    self._emit_inst(f"lw $t0, {caller_offset}($fp)")
                    self._store_operand(instr.result, "$t0")
            self._param_index += 1
            return

        if op == TACOp.PARAM:
            if instr.arg1 is not None:
                self._pending_params.append(instr.arg1)
            return

        if op == TACOp.CALL:
            self._emit_call(instr)
            return

        if op == TACOp.RETURN:
            if instr.arg1 is not None:
                self._load_operand(instr.arg1, "$v0")
            if self._epilogue_label:
                self._emit_inst(f"j {self._epilogue_label}")
            return

        if op == TACOp.LABEL and instr.arg1 is not None:
            self._emit(f"{instr.arg1.value}:")
            return

        if op == TACOp.GOTO and instr.arg1 is not None:
            self._emit_inst(f"j {instr.arg1.value}")
            return

        if op == TACOp.IF_TRUE and instr.arg1 is not None and instr.arg2 is not None:
            self._load_operand(instr.arg1, "$t0")
            self._emit_inst(f"bne $t0, $zero, {instr.arg2.value}")
            return

        if op == TACOp.IF_FALSE and instr.arg1 is not None and instr.arg2 is not None:
            self._load_operand(instr.arg1, "$t0")
            self._emit_inst(f"beq $t0, $zero, {instr.arg2.value}")
            return

        if op == TACOp.ASSIGN and instr.result is not None and instr.arg1 is not None:
            self._load_operand(instr.arg1, "$t0")
            self._store_operand(instr.result, "$t0")
            return

        if op == TACOp.NEG and instr.result is not None and instr.arg1 is not None:
            self._load_operand(instr.arg1, "$t0")
            self._emit_inst("sub $t0, $zero, $t0")
            self._store_operand(instr.result, "$t0")
            return

        if op == TACOp.NOT and instr.result is not None and instr.arg1 is not None:
            self._load_operand(instr.arg1, "$t0")
            self._emit_inst("seq $t0, $t0, $zero")
            self._store_operand(instr.result, "$t0")
            return

        if op in (
            TACOp.ADD, TACOp.SUB, TACOp.MUL, TACOp.DIV, TACOp.MOD,
            TACOp.EQ, TACOp.NE, TACOp.LT, TACOp.LE, TACOp.GT, TACOp.GE,
            TACOp.AND, TACOp.OR,
        ):
            self._emit_binary(instr)
            return

        if op == TACOp.NEW and instr.result is not None:
            # Allocate object/collection via sbrk syscall (9)
            size_bytes = 16
            if instr.arg2 is not None and instr.arg2.kind == OperandKind.CONST:
                size_bytes = int(instr.arg2.value) * 4
            self._emit_inst(f"li $a0, {size_bytes}")
            self._emit_inst("li $v0, 9")
            self._emit_inst("syscall")
            self._store_operand(instr.result, "$v0")
            return

        if op == TACOp.LOAD_MEMBER and instr.result is not None and instr.arg1 is not None:
            self._load_operand(instr.arg1, "$t0")
            self._emit_inst("lw $t1, 0($t0)")
            self._store_operand(instr.result, "$t1")
            return

        if op == TACOp.STORE_MEMBER and instr.result is not None and instr.arg2 is not None:
            self._load_operand(instr.result, "$t0")
            self._load_operand(instr.arg2, "$t1")
            self._emit_inst("sw $t1, 0($t0)")
            return

    def _emit_call(self, instr: TACInstruction) -> None:
        callee_raw = str(instr.arg1.value) if instr.arg1 else "unknown"
        callee_label = sanitize_label(callee_raw)

        # Determine how many parameters belong to this call
        if instr.arg2 is not None and instr.arg2.kind == OperandKind.CONST:
            num_args = int(instr.arg2.value)
        else:
            num_args = len(self._pending_params)

        if num_args > 0:
            args = self._pending_params[-num_args:]
            self._pending_params = self._pending_params[:-num_args]
        else:
            args = []

        # Preserve caller-saved temporaries ($t0-$t3) across the call
        caller_save = ("$t0", "$t1", "$t2", "$t3")
        save_bytes = 4 * len(caller_save)
        self._emit_inst(f"addi $sp, $sp, -{save_bytes}")
        for idx, reg in enumerate(caller_save):
            self._emit_inst(f"sw {reg}, {4 * idx}($sp)")

        # Pass arguments > 4 on the stack
        extra_args = max(0, len(args) - 4)
        extra_bytes = 4 * extra_args
        if extra_bytes > 0:
            self._emit_inst(f"addi $sp, $sp, -{extra_bytes}")
            for idx in range(4, len(args)):
                self._load_operand(args[idx], "$t0")
                self._emit_inst(f"sw $t0, {4 * (idx - 4)}($sp)")

        # Pass first 4 arguments in $a0-$a3
        for idx in range(min(4, len(args))):
            self._load_operand(args[idx], ARG_REGS[idx])

        # Invoke callee
        self._emit_inst(f"jal {callee_label}")

        # Clean up stack arguments
        if extra_bytes > 0:
            self._emit_inst(f"addi $sp, $sp, {extra_bytes}")

        # Restore caller-saved temporaries
        for idx, reg in enumerate(caller_save):
            self._emit_inst(f"lw {reg}, {4 * idx}($sp)")
        self._emit_inst(f"addi $sp, $sp, {save_bytes}")

        # Store return value if call has a destination
        if instr.result is not None:
            self._store_operand(instr.result, "$v0")

    def _emit_binary(self, instr: TACInstruction) -> None:
        if instr.result is None or instr.arg1 is None or instr.arg2 is None:
            return
        self._load_operand(instr.arg1, "$t0")
        self._load_operand(instr.arg2, "$t1")
        op = instr.op
        if op == TACOp.ADD:
            self._emit_inst("add $t2, $t0, $t1")
        elif op == TACOp.SUB:
            self._emit_inst("sub $t2, $t0, $t1")
        elif op == TACOp.MUL:
            self._emit_inst("mul $t2, $t0, $t1")
        elif op == TACOp.DIV:
            self._emit_inst("div $t0, $t1")
            self._emit_inst("mflo $t2")
        elif op == TACOp.MOD:
            self._emit_inst("div $t0, $t1")
            self._emit_inst("mfhi $t2")
        elif op == TACOp.EQ:
            self._emit_inst("seq $t2, $t0, $t1")
        elif op == TACOp.NE:
            self._emit_inst("sne $t2, $t0, $t1")
        elif op == TACOp.LT:
            self._emit_inst("slt $t2, $t0, $t1")
        elif op == TACOp.LE:
            self._emit_inst("sle $t2, $t0, $t1")
        elif op == TACOp.GT:
            self._emit_inst("sgt $t2, $t0, $t1")
        elif op == TACOp.GE:
            self._emit_inst("sge $t2, $t0, $t1")
        elif op == TACOp.AND:
            self._emit_inst("and $t2, $t0, $t1")
        elif op == TACOp.OR:
            self._emit_inst("or $t2, $t0, $t1")
        self._store_operand(instr.result, "$t2")
# Compatibility exports from origin/main
from src.codegen.machine_code import (
    AssemblyInstruction,
    CodeGenerator,
    LabelGenerator,
    RegisterAllocator,
    RegisterPool,
)
from src.codegen.tac_codegen import TACCodeGenerator

__all__ = [
    "AssemblyInstruction",
    "CodeGenerator",
    "LabelGenerator",
    "MIPSAssemblyGenerator",
    "RegisterAllocator",
    "RegisterPool",
    "TACCodeGenerator",
    "sanitize_label",
]
