"""Translate array indexing and stack-like memory operations into lw/sw."""

from src.ir.tac_generator import TACInstruction, TACOp, OperandKind

class MemoryOpsMixin:
    """Memory handlers for a CodeGenerator subclass."""

    def _memory_address_of(self, operand):
        if operand is None:
            raise ValueError("Memory operand is required")

        if operand.kind not in (
            OperandKind.VAR,
            OperandKind.TEMP
        ):
            raise ValueError("Memory base must be a variable or temporary")

        frame = getattr(self, "stack_frame", None)

        if frame is not None:
            try:
                return frame.address_of(str(operand.value))
            except KeyError:
                pass

        return str(operand.value)

    def _load_memory_value(self, operand, register):
        if operand is None:
            raise ValueError("Memory value is required")

        if operand.kind == OperandKind.CONST:
            if not isinstance(operand.value, (int, bool)):
                raise ValueError(
                    "Memory index/stack value must be numeric"
                )

            self.emit("li", register, int(operand.value))
            return

        if operand.kind in (
            OperandKind.VAR,
            OperandKind.TEMP
        ):
            address = self._memory_address_of(operand)

            if isinstance(address, str) and address.startswith("$a"):
                self.emit("move", register, address)
            else:
                self.emit("lw", register, address)

            return

        raise ValueError(
            "Expected a variable, temporary or integer constant"
        )

    def _allocate_working_registers(self, count):
        registers = []

        try:
            for _ in range(count):
                registers.append(self.allocate_register())

            return registers

        except Exception:
            for register in registers:
                self.release_register(register)

            raise

    def generate_memory_instruction(
        self,
        instruction: TACInstruction
    ) -> bool:
        """Generate array/stack memory code; return False if unsupported."""

        if instruction.op == TACOp.LOAD_INDEX:
            self.handle_LOAD_INDEX(instruction)
            return True

        if instruction.op == TACOp.STORE_INDEX:
            self.handle_STORE_INDEX(instruction)
            return True

        # The current TACOp enum does not define PUSH or POP.
        # These handlers are available if the group adds those opcodes.

        opcode = getattr(
            instruction.op,
            "value",
            str(instruction.op)
        ).upper()

        if opcode in ("PUSH", "STACK_PUSH"):
            self.handle_STACK_PUSH(instruction)
            return True

        if opcode in ("POP", "STACK_POP"):
            self.handle_STACK_POP(instruction)
            return True

        return False

    def handle_LOAD_INDEX(self, instruction):
        """Translate result = base[index]."""

        registers = self._allocate_working_registers(4)

        base_reg, index_reg, scale_reg, address_reg = registers

        try:
            self._load_memory_value(
                instruction.arg1,
                base_reg
            )

            self._load_memory_value(
                instruction.arg2,
                index_reg
            )

            # Each element occupies four bytes.
            self.emit("li", scale_reg, 4)
            self.emit("mul", scale_reg, index_reg, scale_reg)

            # Calculate the element address.
            self.emit(
                "add",
                address_reg,
                base_reg,
                scale_reg
            )

            destination = self._memory_address_of(
                instruction.result
            )

            self.emit("lw", scale_reg, f"0({address_reg})")
            self.emit("sw", scale_reg, destination)

        finally:
            for register in registers:
                self.release_register(register)

    def handle_STORE_INDEX(self, instruction):
        """Translate base[index] = value."""

        registers = self._allocate_working_registers(4)

        base_reg, index_reg, scale_reg, value_reg = registers
        address_reg = None

        try:
            self._load_memory_value(
                instruction.result,
                base_reg
            )

            self._load_memory_value(
                instruction.arg1,
                index_reg
            )

            address_reg = self.allocate_register()

            self.emit("li", scale_reg, 4)
            self.emit("mul", scale_reg, index_reg, scale_reg)

            self.emit(
                "add",
                address_reg,
                base_reg,
                scale_reg
            )

            self._load_memory_value(
                instruction.arg2,
                value_reg
            )

            self.emit(
                "sw",
                value_reg,
                f"0({address_reg})"
            )

        finally:
            for register in registers:
                self.release_register(register)

            if address_reg is not None:
                self.release_register(address_reg)

    def handle_STACK_PUSH(self, instruction):
        """Push instruction.arg1 onto the stack."""

        registers = self._allocate_working_registers(1)
        value_reg = registers[0]

        try:
            self._load_memory_value(
                instruction.arg1,
                value_reg
            )

            self.emit("add", "$sp", "$sp", -4)
            self.emit("sw", value_reg, "0($sp)")

        finally:
            self.release_register(value_reg)

    def handle_STACK_POP(self, instruction):
        """Pop the top stack word into instruction.result."""

        registers = self._allocate_working_registers(1)
        value_reg = registers[0]

        try:
            self.emit("lw", value_reg, "0($sp)")

            self.emit(
                "sw",
                value_reg,
                self._memory_address_of(instruction.result)
            )

            self.emit("add", "$sp", "$sp", 4)

        finally:
            self.release_register(value_reg)

    handle_load_index = handle_LOAD_INDEX
    handle_store_index = handle_STORE_INDEX
    handle_stack_push = handle_STACK_PUSH
    handle_stack_pop = handle_STACK_POP