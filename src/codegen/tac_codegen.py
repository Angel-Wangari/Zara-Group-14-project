"""Code generation for arithmetic and assignment TAC instructions."""

from typing import Iterable, List, Union

from src.codegen.machine_code import AssemblyInstruction, CodeGenerator
from src.ir.tac_generator import OperandKind, TACInstruction, TACOp, TACOperand


class TACCodeGenerator(CodeGenerator):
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
        for instruction in instructions:
            self.generate_instruction(instruction)
        return self.get_instructions()

    def generate_instruction(self, instruction: TACInstruction) -> None:
        """Append assembly for one arithmetic, comparison, or assignment TAC."""
        if not isinstance(instruction, TACInstruction):
            raise TypeError("Expected a TACInstruction")

        if instruction.op == TACOp.ASSIGN:
            destination = self._memory_operand(instruction.result, "result")
            source = self._read_operand(instruction.arg1, "arg1")
            registers: List[str] = []
            try:
                value_register = self.allocate_register()
                registers.append(value_register)
                self._load(source, value_register)
                self.emit("sw", value_register, destination, comment=instruction.comment)
            finally:
                for register in registers:
                    self.release_register(register)
            return

        mnemonic = self._BINARY_MNEMONICS.get(instruction.op)
        if mnemonic is None:
            raise NotImplementedError(
                f"TAC operation {instruction.op!s} is not supported by TACCodeGenerator"
            )

        destination = self._memory_operand(instruction.result, "result")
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
            self.emit("sw", result_register, destination)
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
            self.emit("lw", register, value)
        else:
            self.emit("li", register, value)
