"""Code generation for arithmetic and assignment TAC instructions."""

from typing import Iterable, List, Union

from src.codegen.machine_code import AssemblyInstruction, CodeGenerator
from src.ir.tac_generator import OperandKind, TACInstruction, TACOp, TACOperand
from src.codegen.calling_convention import CallingConventionMixin
from src.codegen.control_flow import ControlFlowMixin
from src.codegen.memory_ops import MemoryOpsMixin
from src.codegen.object_model import ObjectModelMixin
from src.codegen.stack_frame import StackFrameMixin

class TACCodeGenerator(
    ObjectModelMixin,
    CallingConventionMixin,
    ControlFlowMixin,
    MemoryOpsMixin,
    StackFrameMixin,
    CodeGenerator,
):
    """Translate supported TAC operations into register-based assembly."""

    _BINARY_MNEMONICS = {
        TACOp.ADD: "add",
        TACOp.SUB: "sub",
        TACOp.MUL: "mul",
        TACOp.DIV: "div",
        TACOp.GT: "sgt",
        TACOp.EQ: "seq",
    }

    def generate(
        self, instructions: Iterable[TACInstruction]
    ) -> List[Union[AssemblyInstruction, str]]:
        """Generate assembly for a sequence of supported TAC instructions."""
        self.reset()
        tac_instructions = self.lower_object_tac(list(instructions))
        global_data: dict[str, int] = {}
        runtime_instructions: List[TACInstruction] = []
        in_global_scope = True

        for instruction in tac_instructions:
            if not isinstance(instruction, TACInstruction):
                raise TypeError("Expected a TACInstruction")
            if instruction.op == TACOp.FUNC_BEGIN:
                in_global_scope = False

            if in_global_scope and instruction.result is not None:
                result = instruction.result
                if (
                    instruction.op == TACOp.ASSIGN
                    and result.kind == OperandKind.VAR
                    and instruction.arg1 is not None
                    and instruction.arg1.kind == OperandKind.CONST
                    and isinstance(instruction.arg1.value, (int, bool))
                ):
                    name = self._memory_operand(result, "result")
                    global_data[name] = int(instruction.arg1.value)
                    continue

            runtime_instructions.append(instruction)

        object_data = self.object_data_lines()
        if global_data or object_data:
            self.emit_directive(".data")
            for name, value in global_data.items():
                self.emit_line(f"{name}: .word {value}")
            for line in object_data:
                self.emit_line(line)
            self.emit_directive(".text")

        if any(instr.op == TACOp.FUNC_BEGIN for instr in runtime_instructions):
            self.prepare_stack_frames(runtime_instructions)

        for instruction in runtime_instructions:
            self.generate_instruction(instruction)
        return self.get_instructions()

    def generate_instruction(self, instruction: TACInstruction) -> None:
        """Append assembly for one arithmetic, comparison, or assignment TAC."""
        if not isinstance(instruction, TACInstruction):
            raise TypeError("Expected a TACInstruction")
        if self.generate_call_instruction(instruction):
            return
        if self.generate_control_flow(instruction):
            return
        if self.generate_memory_instruction(instruction):
            return
        if self.generate_object_instruction(instruction):
            return

        if instruction.op == TACOp.ASSIGN:
            destination = self._resolve_address(
                self._memory_operand(instruction.result, "result")
            )
            source = self._read_operand(instruction.arg1, "arg1")
            registers: List[str] = []
            try:
                value_register = self.allocate_register()
                registers.append(value_register)
                self._load(source, value_register)
                self._store(value_register, destination, instruction.comment)
            finally:
                for register in registers:
                    self.release_register(register)
            return

        mnemonic = self._BINARY_MNEMONICS.get(instruction.op)
        if mnemonic is None:
            raise NotImplementedError(
                f"TAC operation {instruction.op!s} is not supported by TACCodeGenerator"
            )

        destination = self._resolve_address(
            self._memory_operand(instruction.result, "result")
        )
        left = self._read_operand(instruction.arg1, "arg1")
        right = self._read_operand(instruction.arg2, "arg2")
        registers: List[str] = []
        try:
            left_register = self.allocate_register()
            registers.append(left_register)
            right_register = self.allocate_register()
            registers.append(right_register)
            result_register = self.allocate_register()
            registers.append(result_register)

            self._load(left, left_register)
            self._load(right, right_register)
            self.emit(
                mnemonic,
                result_register,
                left_register,
                right_register,
                comment=instruction.comment,
            )
            self._store(result_register, destination)
        finally:
            for register in registers:
                self.release_register(register)

    @staticmethod
    def _memory_operand(operand: TACOperand | None, position: str) -> str:
        if operand is None or operand.kind not in (OperandKind.VAR, OperandKind.TEMP):
            raise ValueError(f"TAC {position} must be a variable or temporary")
        if not isinstance(operand.value, str) or not operand.value:
            raise ValueError(f"TAC {position} must have a non-empty name")
        return operand.value

    @classmethod
    def _read_operand(cls, operand: TACOperand | None, position: str) -> tuple[str, object]:
        if operand is None:
            raise ValueError(f"TAC {position} is required")
        if operand.kind in (OperandKind.VAR, OperandKind.TEMP):
            return "memory", cls._memory_operand(operand, position)
        if operand.kind == OperandKind.CONST:
            if isinstance(operand.value, (int, bool)):
                return "constant", int(operand.value)
            raise ValueError(
                f"TAC {position} constant must be an integer or boolean"
            )
        raise ValueError(f"TAC {position} must be a variable, temporary, or constant")

    def _load(self, source: tuple[str, object], register: str) -> None:
        kind, value = source
        if kind == "memory":
            address = self._resolve_address(value)
            if address.startswith("$a"):
                self.emit("move", register, address)
            else:
                self.emit("lw", register, address)
        else:
            self.emit("li", register, value)

    def _resolve_address(self, name: str) -> str:
        """Frame slot ('8($fp)' or '$a0') inside a function, else the label."""
        frame = getattr(self, "stack_frame", None)
        if frame is not None:
            try:
                return frame.address_of(name)
            except KeyError:
                pass
        return name

    def _store(self, register: str, address: str, comment: str | None = None) -> None:
        if address.startswith("$a"):
            self.emit("move", address, register, comment=comment)
        else:
            self.emit("sw", register, address, comment=comment)