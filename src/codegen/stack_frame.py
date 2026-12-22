"""Stack-frame layout and frame-relative operand addressing."""

from dataclasses import dataclass, field
from typing import Dict, Iterable, Optional

from src.ir.tac_generator import TACInstruction, TACOp, OperandKind


WORD_SIZE = 4
SAVED_AREA_SIZE = 8


@dataclass
class StackFrame:
    """Offsets and frame size for one function."""

    function_name: str

    local_offsets: Dict[str, int] = field(default_factory=dict)
    parameter_offsets: Dict[str, object] = field(default_factory=dict)
    temporary_offsets: Dict[str, int] = field(default_factory=dict)
    outgoing_offsets: Dict[int, int] = field(default_factory=dict)

    _next_local_offset: int = SAVED_AREA_SIZE

    def allocate_local(self, name: str) -> int:
        if name not in self.local_offsets:
            self.local_offsets[name] = self._next_local_offset
            self._next_local_offset += WORD_SIZE

        return self.local_offsets[name]

    def allocate_parameter(self, name: str, index: int):
        if index < 0:
            raise ValueError("Parameter index cannot be negative")

        if index < 4:
            location = f"$a{index}"
        else:
            location = -(index - 3) * WORD_SIZE

        self.parameter_offsets[name] = location
        return location

    def allocate_temporary(self, name: str) -> int:
        if name not in self.temporary_offsets:
            self.temporary_offsets[name] = self._next_local_offset
            self._next_local_offset += WORD_SIZE

        return self.temporary_offsets[name]

    def allocate_outgoing(self, argument_index: int) -> int:
        if argument_index < 4:
            raise ValueError(
                "Only arguments after the fourth use outgoing stack slots"
            )

        if argument_index not in self.outgoing_offsets:
            self.outgoing_offsets[argument_index] = self._next_local_offset
            self._next_local_offset += WORD_SIZE

        return self.outgoing_offsets[argument_index]

    @property
    def frame_size(self) -> int:
        size = max(self._next_local_offset, SAVED_AREA_SIZE)
        return ((size + WORD_SIZE - 1) // WORD_SIZE) * WORD_SIZE

    def address_of(self, name: str) -> str:
        if name in self.local_offsets:
            return f"{self.local_offsets[name]}($fp)"

        if name in self.temporary_offsets:
            return f"{self.temporary_offsets[name]}($fp)"

        if name in self.parameter_offsets:
            location = self.parameter_offsets[name]

            if isinstance(location, str):
                return location

            return f"{location}($fp)"

        raise KeyError(
            f"No stack-frame slot has been allocated for '{name}'"
        )


class StackFrameManager:
    """Build frame layouts from function TAC instructions."""

    def __init__(self):
        self.frames: Dict[str, StackFrame] = {}
        self.current_frame: Optional[StackFrame] = None

    def begin_function(self, function_name: str) -> StackFrame:
        frame = StackFrame(function_name)

        self.frames[function_name] = frame
        self.current_frame = frame

        return frame

    def end_function(self):
        self.current_frame = None

    def scan(self, instructions: Iterable[TACInstruction]):
        """Precompute parameter, local and temporary slots."""

        self.frames.clear()
        current = None
        parameter_index = 0

        for instruction in instructions:

            if instruction.op == TACOp.FUNC_BEGIN:
                name = str(
                    instruction.arg1.value
                    if instruction.arg1 else "anonymous"
                )

                current = self.begin_function(name)
                parameter_index = 0
                continue

            if instruction.op == TACOp.FUNC_END:
                current = None
                self.end_function()
                continue

            if current is None:
                continue

            if (
                instruction.op == TACOp.PARAM_DECL
                and instruction.result is not None
            ):
                current.allocate_parameter(
                    str(instruction.result.value),
                    parameter_index
                )
                parameter_index += 1
                continue

            for operand in (
                instruction.result,
                instruction.arg1,
                instruction.arg2
            ):
                if operand is None:
                    continue

                if operand.kind not in (
                    OperandKind.VAR,
                    OperandKind.TEMP
                ):
                    continue

                name = str(operand.value)

                if operand.kind == OperandKind.TEMP:
                    current.allocate_temporary(name)

                elif name not in current.parameter_offsets:
                    current.allocate_local(name)

        return self.frames

    def get_frame(self, function_name: str) -> StackFrame:
        if function_name not in self.frames:
            raise KeyError(
                f"No stack frame found for function '{function_name}'"
            )

        return self.frames[function_name]

    def address_of(
        self,
        name: str,
        function_name: Optional[str] = None
    ) -> str:

        frame = self.current_frame

        if function_name is not None:
            frame = self.get_frame(function_name)

        if frame is None:
            raise RuntimeError("No active stack frame")

        return frame.address_of(name)


class StackFrameMixin:
    """Optional CodeGenerator mixin for function prologues and epilogues."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.stack_frames = StackFrameManager()
        self.stack_frame: Optional[StackFrame] = None

    def reset(self):
        super().reset()

        self.stack_frames = StackFrameManager()
        self.stack_frame = None

    def prepare_stack_frames(self, instructions):
        return self.stack_frames.scan(instructions)

    def begin_stack_frame(
        self,
        function_name: str,
        frame: Optional[StackFrame] = None
    ):

        self.stack_frame = (
            frame or self.stack_frames.get_frame(function_name)
        )

        self.emit_label(function_name)

        # Preserve the caller's frame pointer before changing $fp.
        self.emit("move", "$t9", "$fp")
        self.emit("add", "$sp", "$sp", -self.stack_frame.frame_size)
        self.emit("move", "$fp", "$sp")

        self.emit("sw", "$ra", "0($fp)")
        self.emit("sw", "$t9", "4($fp)")

        return self.stack_frame

    def end_stack_frame(self):
        if self.stack_frame is None:
            raise RuntimeError("No active stack frame to close")

        self.emit("lw", "$ra", "0($fp)")
        self.emit("lw", "$fp", "4($fp)")
        self.emit("add", "$sp", "$sp", self.stack_frame.frame_size)
        self.emit("jr", "$ra")

        self.stack_frame = None