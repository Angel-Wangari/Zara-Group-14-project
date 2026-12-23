"""MIPS32 calling convention mixin for TACCodeGenerator.

Week 10 implementation integrated into the shared TACCodeGenerator mixin stack:
1. Function and Week 9 OOP method prologues/epilogues with StackFrameMixin.
2. TAC PARAM and CALL translation into $a0-$a3 / stack arguments and `jal`.
3. Method & constructor call label sanitization (ClassName.method -> ClassName__method)
   with receiver (`self`) passed in $a0 as the first parameter.
4. Preservation of caller-saved ($t0-$t3) and callee-saved ($s0-$s3) registers
   across recursive and nested calls.
"""

from typing import List, Optional, Tuple

from src.ir.tac_generator import OperandKind, TACInstruction, TACOp, TACOperand


WORD_SIZE = 4
ARG_REGS: Tuple[str, ...] = ("$a0", "$a1", "$a2", "$a3")
CALLER_SAVED_REGS: Tuple[str, ...] = ("$t0", "$t1", "$t2", "$t3")
CALLEE_SAVED_REGS: Tuple[str, ...] = ("$s0", "$s1", "$s2", "$s3")


def sanitize_label(name: str) -> str:
    """Convert a Zara function/method name into a valid MIPS label."""
    return name.replace(".", "__")


class CallingConventionMixin:
    """Handlers for FUNC_BEGIN, FUNC_END, PARAM_DECL, PARAM, CALL, and RETURN."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._pending_params: List[TACOperand] = []
        self._param_index: int = 0
        self._current_func_label: Optional[str] = None
        self._epilogue_label: Optional[str] = None

    def reset(self):
        super().reset()
        self._pending_params = []
        self._param_index = 0
        self._current_func_label = None
        self._epilogue_label = None

    def _operand_address(self, operand: TACOperand) -> str:
        name = str(operand.value)
        frame = getattr(self, "stack_frame", None)
        if frame is not None:
            return frame.address_of(name)
        return name

    def _load_call_operand(self, operand: TACOperand, target_reg: str) -> None:
        if operand.kind == OperandKind.CONST:
            val = operand.value
            if isinstance(val, bool):
                self.emit("li", target_reg, int(val))
            elif val is None:
                self.emit("li", target_reg, 0)
            else:
                self.emit("li", target_reg, int(val))
        elif operand.kind in (OperandKind.VAR, OperandKind.TEMP):
            addr = self._operand_address(operand)
            if isinstance(addr, str) and addr.startswith("$a"):
                if addr != target_reg:
                    self.emit("move", target_reg, addr)
            else:
                self.emit("lw", target_reg, addr)
        elif operand.kind == OperandKind.LABEL:
            self.emit("la", target_reg, str(operand.value))
        else:
            self.emit("li", target_reg, 0)

    def _store_call_operand(self, operand: TACOperand, source_reg: str) -> None:
        if operand.kind in (OperandKind.VAR, OperandKind.TEMP):
            addr = self._operand_address(operand)
            if isinstance(addr, str) and addr.startswith("$a"):
                if addr != source_reg:
                    self.emit("move", addr, source_reg)
            else:
                self.emit("sw", source_reg, addr)

    def _emit_call_jump(self, callee_raw: str, callee_label: str, comment=None) -> None:
        """Transfer control to the callee (ObjectModelMixin overrides this
        to dispatch methods through the receiver's vtable)."""
        self.emit("jal", callee_label, comment=comment)

    def generate_call_instruction(self, instruction: TACInstruction) -> bool:
        """Generate assembly for function/method calling convention TAC ops."""
        handlers = {
            TACOp.FUNC_BEGIN: self._handle_func_begin,
            TACOp.FUNC_END: self._handle_func_end,
            TACOp.PARAM_DECL: self._handle_param_decl,
            TACOp.PARAM: self._handle_param,
            TACOp.CALL: self._handle_call,
            TACOp.RETURN: self._handle_return,
            TACOp.CLASS_BEGIN: lambda _instr: None,
            TACOp.CLASS_END: lambda _instr: None,
        }
        handler = handlers.get(instruction.op)
        if handler is None:
            return False
        handler(instruction)
        return True

    def _handle_func_begin(self, instruction: TACInstruction) -> None:
        raw_name = (
            str(instruction.arg1.value)
            if instruction.arg1 is not None
            else str(instruction.result.value) if instruction.result is not None else "anon"
        )
        label = sanitize_label(raw_name)
        self._current_func_label = label
        self._epilogue_label = f"{label}__epilogue"
        self._param_index = 0
        self._pending_params = []

        # Reuse StackFrameMixin frame if scanned under raw_name or sanitized label
        frame = None
        if raw_name in self.stack_frames.frames:
            frame = self.stack_frames.frames[raw_name]
        elif label in self.stack_frames.frames:
            frame = self.stack_frames.frames[label]
        else:
            frame = self.stack_frames.begin_function(raw_name)

        self.begin_stack_frame(label, frame=frame)

        # Save callee-saved registers ($s0-$s3) on stack
        save_bytes = WORD_SIZE * len(CALLEE_SAVED_REGS)
        self.emit("addi", "$sp", "$sp", -save_bytes)
        for idx, reg in enumerate(CALLEE_SAVED_REGS):
            self.emit("sw", reg, f"{WORD_SIZE * idx}($sp)")

    def _handle_func_end(self, instruction: TACInstruction) -> None:
        if self._epilogue_label is not None:
            self.emit_label(self._epilogue_label)

        # Restore callee-saved registers ($s0-$s3)
        save_bytes = WORD_SIZE * len(CALLEE_SAVED_REGS)
        for idx, reg in enumerate(CALLEE_SAVED_REGS):
            self.emit("lw", reg, f"{WORD_SIZE * idx}($sp)")
        self.emit("addi", "$sp", "$sp", save_bytes)

        self.end_stack_frame()
        self._current_func_label = None
        self._epilogue_label = None

    def _handle_param_decl(self, instruction: TACInstruction) -> None:
        if instruction.result is not None:
            if self._param_index < 4:
                arg_reg = ARG_REGS[self._param_index]
                self._store_call_operand(instruction.result, arg_reg)
            else:
                # Caller pushed extra args right before `jal` (at 0($sp), 4($sp), ...).
                # After begin_stack_frame decrements $sp by frame_size and sets $fp = $sp,
                # extra arg i sits at frame_size + (i - 4) * WORD_SIZE($fp).
                frame = getattr(self, "stack_frame", None)
                frame_size = frame.frame_size if frame is not None else 0
                caller_offset = frame_size + (self._param_index - 4) * WORD_SIZE
                self.emit("lw", "$t0", f"{caller_offset}($fp)")
                self._store_call_operand(instruction.result, "$t0")
        self._param_index += 1

    def _handle_param(self, instruction: TACInstruction) -> None:
        if instruction.arg1 is not None:
            self._pending_params.append(instruction.arg1)

    def _handle_call(self, instruction: TACInstruction) -> None:
        callee_raw = str(instruction.arg1.value) if instruction.arg1 is not None else "unknown"
        callee_label = sanitize_label(callee_raw)

        if instruction.arg2 is not None and instruction.arg2.kind == OperandKind.CONST:
            num_args = int(instruction.arg2.value)
        else:
            num_args = len(self._pending_params)

        if num_args > 0:
            args = self._pending_params[-num_args:]
            self._pending_params = self._pending_params[:-num_args]
        else:
            args = []

        # Preserve caller-saved registers ($t0-$t3) across the call
        save_bytes = WORD_SIZE * len(CALLER_SAVED_REGS)
        self.emit("addi", "$sp", "$sp", -save_bytes)
        for idx, reg in enumerate(CALLER_SAVED_REGS):
            self.emit("sw", reg, f"{WORD_SIZE * idx}($sp)")

        # Push arguments beyond the first 4 onto the stack
        extra_args = max(0, len(args) - 4)
        extra_bytes = WORD_SIZE * extra_args
        if extra_bytes > 0:
            self.emit("addi", "$sp", "$sp", -extra_bytes)
            for idx in range(4, len(args)):
                self._load_call_operand(args[idx], "$t0")
                self.emit("sw", "$t0", f"{WORD_SIZE * (idx - 4)}($sp)")

        # Pass first 4 arguments in $a0-$a3 (Week 9 `self` receiver is arg 0 -> $a0)
        for idx in range(min(4, len(args))):
            self._load_call_operand(args[idx], ARG_REGS[idx])

            self._emit_call_jump(callee_raw, callee_label, instruction.comment)

        # Clean up outgoing stack arguments
        if extra_bytes > 0:
            self.emit("addi", "$sp", "$sp", extra_bytes)

        # Restore caller-saved registers ($t0-$t3)
        for idx, reg in enumerate(CALLER_SAVED_REGS):
            self.emit("lw", reg, f"{WORD_SIZE * idx}($sp)")
        self.emit("addi", "$sp", "$sp", save_bytes)

        # Store return value if the CALL captures a result
        if instruction.result is not None:
            self._store_call_operand(instruction.result, "$v0")

    def _handle_return(self, instruction: TACInstruction) -> None:
        if instruction.arg1 is not None:
            self._load_call_operand(instruction.arg1, "$v0")
        if self._epilogue_label is not None:
            self.emit("j", self._epilogue_label)
