"""Translate TAC control-flow instructions into Zara target branches."""

from typing import Dict

from src.ir.tac_generator import TACInstruction, TACOp, TACOperand, OperandKind


class ControlFlowMixin:
    """Handlers for LABEL, GOTO, IF_FALSE and IF_TRUE."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._tac_label_map: Dict[str, str] = {}

    def reset_control_flow(self):
        self._tac_label_map.clear()

    @staticmethod
    def _label_value(label):
        if isinstance(label, TACOperand):
            label = label.value
        if label is None:
            raise ValueError("Control-flow instruction requires a label")
        return str(label)

    def _assembly_label(self, tac_label):
        key = self._label_value(tac_label)

        if key not in self._tac_label_map:
            safe = "".join(
                ch if ch.isalnum() or ch == "_" else "_"
                for ch in key
            )
            self._tac_label_map[key] = f"tac_{safe}"

        return self._tac_label_map[key]

    def _load_branch_condition(self, operand, register):
        if operand is None:
            raise ValueError("Conditional branch is missing its condition")

        if operand.kind == OperandKind.CONST:
            if isinstance(operand.value, bool):
                value = int(operand.value)
            elif isinstance(operand.value, (int, float)):
                value = int(operand.value)
            else:
                raise ValueError("Branch condition must be numeric or boolean")

            self.emit("li", register, value)
            return

        if operand.kind not in (OperandKind.VAR, OperandKind.TEMP):
            raise ValueError("Invalid branch condition operand")

        address = operand.value
        frame = getattr(self, "stack_frame", None)

        if frame is not None:
            address = frame.address_of(str(operand.value))

        if isinstance(address, str) and address.startswith("$a"):
            self.emit("move", register, address)
        else:
            self.emit("lw", register, address)

    def generate_control_flow(self, instruction: TACInstruction) -> bool:
        """Generate assembly for a control-flow TAC instruction."""

        handlers = {
            TACOp.LABEL: self.handle_LABEL,
            TACOp.GOTO: self.handle_GOTO,
            TACOp.IF_FALSE: self.handle_IF_FALSE,
            TACOp.IF_TRUE: self.handle_IF_TRUE,
        }

        handler = handlers.get(instruction.op)

        if handler is None:
            return False

        handler(instruction)
        return True

    def handle_LABEL(self, instruction):
        self.emit_label(self._assembly_label(instruction.result))

    def handle_GOTO(self, instruction):
        self.emit("b", self._assembly_label(instruction.result))

    def handle_IF_FALSE(self, instruction):
        register = self.allocate_register()

        try:
            self._load_branch_condition(instruction.arg1, register)
            self.emit(
                "beqz",
                register,
                self._assembly_label(instruction.result)
            )
        finally:
            self.release_register(register)

    def handle_IF_TRUE(self, instruction):
        register = self.allocate_register()

        try:
            self._load_branch_condition(instruction.arg1, register)
            self.emit(
                "bnez",
                register,
                self._assembly_label(instruction.result)
            )
        finally:
            self.release_register(register)

    handle_label = handle_LABEL
    handle_goto = handle_GOTO
    handle_if_false = handle_IF_FALSE
    handle_if_true = handle_IF_TRUE