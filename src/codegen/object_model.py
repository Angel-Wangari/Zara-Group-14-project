"""Object model code generation for Zara classes, objects and inheritance.

Runtime object layout (all slots are 4 bytes)::

    block + 0  : class descriptor pointer   <- object header
    block + 4  : field 0                    <- object reference points HERE
    block + 8  : field 1
    ...

The object reference therefore points at the first field, so the field
offsets produced by ClassTable.get_layout() (0, 4, 8, ...) are used unchanged
by the TAC (``*(obj + 4) = 3``).  The header is reached with ``-4(obj)``.
Inherited fields keep their parent offsets, so a Dog can be used wherever
an Animal is expected.

Class descriptor / vtable (emitted in .data, one per class)::

    class_Dog: .word <parent descriptor or 0>, <instance size>, <method slots...>
                      +0                       +4               +8, +12, ...

A virtual method with slot k is found at ``8 + 4*k`` in the descriptor. A
child class keeps the slot numbers of its parent and replaces the entry of an
overridden method, so ``obj.method()`` calls the right override at run time.

Heap: bump allocator.  ``heap_ptr`` holds the next free address inside the
``heap_start`` region.  The region is zero-filled, so every object starts with
zeroed fields before its default values are written.
"""

from typing import Dict, List, Optional

from src.codegen.calling_convention import sanitize_label
from src.ir.tac_generator import OperandKind, TACInstruction, TACOp, TACOperand

WORD = 4
HEADER_SIZE = WORD                 # descriptor pointer stored at -4(obj)
DESCRIPTOR_HEADER_SIZE = 2 * WORD  # parent pointer + instance size
HEAP_BYTES = 65536

# TAC ops whose `result` operand is written (everything else reads it).
_WRITES_RESULT = {
    TACOp.ASSIGN, TACOp.ADD, TACOp.SUB, TACOp.MUL, TACOp.DIV, TACOp.MOD,
    TACOp.EQ, TACOp.NE, TACOp.LT, TACOp.LE, TACOp.GT, TACOp.GE,
    TACOp.AND, TACOp.OR, TACOp.NOT, TACOp.NEG,
    TACOp.LOAD_INDEX, TACOp.LOAD_MEMBER, TACOp.CALL, TACOp.NEW,
    TACOp.ARRAY_ALLOC,
}


def class_label(class_name: str) -> str:
    """Data label of a class descriptor/vtable."""
    return f"class_{class_name}"


class ObjectModelMixin:
    """Handlers for NEW, LOAD_MEMBER, STORE_MEMBER and virtual method calls."""

    def __init__(self, *args, class_table=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.class_table = class_table
        self._field_defaults: Dict[str, Dict[str, int]] = {}
        self._object_temp_counter = 0

    def reset(self):
        super().reset()
        self._field_defaults = {}
        self._object_temp_counter = 0

    # ------------------------------------------------------------------
    # Class layout and vtable construction
    # ------------------------------------------------------------------
    def _classes(self) -> Dict[str, object]:
        return self.class_table.classes if self.class_table is not None else {}

    def _class_chain(self, class_name: str) -> List[str]:
        """Return [root, ..., class_name]."""
        chain: List[str] = []
        current: Optional[str] = class_name
        while current:
            chain.append(current)
            current = self._classes()[current].parent
        chain.reverse()
        return chain

    def method_slots(self, class_name: str) -> List[str]:
        """Ordered virtual method names; parent slots come first and keep
        their numbers in every subclass.  Constructors are not virtual."""
        slots: List[str] = []
        for name in self._class_chain(class_name):
            for method in self._classes()[name].methods:
                if method != name and method not in slots:
                    slots.append(method)
        return slots

    def method_entry_label(self, class_name: str, method: str) -> str:
        """Label of the implementation that `class_name` uses for `method`."""
        owner = self.class_table.lookup_method(class_name, method)[0]
        return sanitize_label(f"{owner}.{method}")

    def class_defaults(self, class_name: str) -> Dict[str, int]:
        """Default field values, parent fields first so a child can override."""
        values: Dict[str, int] = {}
        for name in self._class_chain(class_name):
            values.update(self._field_defaults.get(name, {}))
        return values

    def object_data_lines(self) -> List[str]:
        """`.data` lines: one descriptor/vtable per class plus the heap."""
        if not self._classes():
            return []
        lines = ["# ---- class descriptors / vtables ----"]
        for name, info in self._classes().items():
            parent = class_label(info.parent) if info.parent else "0"
            entries = [
                self.method_entry_label(name, method)
                for method in self.method_slots(name)
            ]
            words = ", ".join(
                [parent, str(self.class_table.get_object_size(name))] + entries
            )
            lines.append(f"{class_label(name)}: .word {words}")
        lines.append("# ---- heap (bump allocator) ----")
        lines.append("heap_ptr: .word heap_start")
        lines.append(f"heap_start: .space {HEAP_BYTES}")
        return lines

    # ------------------------------------------------------------------
    # TAC lowering: make implicit `self` and field accesses explicit
    # ------------------------------------------------------------------
    def _new_object_temp(self) -> TACOperand:
        operand = TACOperand(OperandKind.TEMP, f"tobj{self._object_temp_counter}")
        self._object_temp_counter += 1
        return operand

    def _find_field_offset(self, class_name: Optional[str], field: str) -> int:
        table = self.class_table
        if table is not None and class_name in table.classes:
            offset = table.get_field_offset(class_name, field)
            if offset is not None:
                return offset
        # Receiver class unknown: inherited fields keep the same offset in
        # every subclass, so the first class that declares the field decides.
        if table is not None:
            for name in table.classes:
                offset = table.get_field_offset(name, field)
                if offset is not None:
                    return offset
        raise ValueError(f"Unknown object field '{field}'")

    def lower_object_tac(
        self, instructions: List[TACInstruction]
    ) -> List[TACInstruction]:
        """Rewrite TAC so the object model can be generated directly.

        * class-level field initializers are removed and kept as defaults
          (they are written by NEW, not executed as global code);
        * every method receives an explicit leading `self` parameter;
        * bare field names inside methods become LOAD_MEMBER/STORE_MEMBER
          on `self`;
        * LOAD_MEMBER/STORE_MEMBER that still name a field get a byte offset.
        """
        if self.class_table is None or not self.class_table.classes:
            return list(instructions)

        table = self.class_table
        out: List[TACInstruction] = []
        current_class: Optional[str] = None
        in_function = False
        method_class: Optional[str] = None
        fields: set = set()
        params: set = set()
        var_class: Dict[str, str] = {}
        temp_class: Dict[str, str] = {}

        def class_of(operand: Optional[TACOperand]) -> Optional[str]:
            if operand is None:
                return None
            if operand.kind == OperandKind.TEMP:
                return temp_class.get(str(operand.value))
            return var_class.get(str(operand.value))

        def is_field(operand: Optional[TACOperand]) -> bool:
            return (
                method_class is not None
                and operand is not None
                and operand.kind == OperandKind.VAR
                and str(operand.value) in fields
                and str(operand.value) not in params
            )

        self_operand = TACOperand(OperandKind.VAR, "self")

        def member_offset(operand: TACOperand) -> TACOperand:
            return TACOperand(
                OperandKind.CONST,
                self._find_field_offset(method_class, str(operand.value)),
            )

        for ins in instructions:
            op = ins.op

            if op == TACOp.CLASS_BEGIN:
                current_class = str(ins.arg1.value)
                out.append(ins)
                continue
            if op == TACOp.CLASS_END:
                current_class = None
                out.append(ins)
                continue

            if op == TACOp.FUNC_BEGIN:
                in_function = True
                name = str(ins.arg1.value)
                owner = name.split(".")[0] if "." in name else None
                method_class = owner if owner in table.classes else None
                fields = set(table.get_layout(method_class)) if method_class else set()
                params = set()
                var_class = {}
                temp_class = {}
                out.append(ins)
                if method_class:
                    out.append(TACInstruction(
                        TACOp.PARAM_DECL,
                        result=self_operand,
                        arg1=TACOperand(OperandKind.TYPE, method_class),
                    ))
                    params.add("self")
                    var_class["self"] = method_class
                continue

            if op == TACOp.FUNC_END:
                in_function = False
                method_class = None
                fields = set()
                params = set()
                out.append(ins)
                continue

            # Class body, outside any method: a field initializer.
            if current_class is not None and not in_function:
                if (
                    op == TACOp.ASSIGN
                    and ins.result is not None
                    and ins.result.kind == OperandKind.VAR
                    and ins.arg1 is not None
                    and ins.arg1.kind == OperandKind.CONST
                    and isinstance(ins.arg1.value, (int, bool))
                ):
                    self._field_defaults.setdefault(current_class, {})[
                        str(ins.result.value)
                    ] = int(ins.arg1.value)
                    continue
                raise ValueError(
                    f"Field initializers in class '{current_class}' must be "
                    "integer or boolean constants"
                )

            if op == TACOp.PARAM_DECL:
                param_name = str(ins.result.value)
                params.add(param_name)
                param_type = str(ins.arg1.value) if ins.arg1 is not None else ""
                if param_type in table.classes:
                    var_class[param_name] = param_type
                out.append(ins)
                continue

            # ----- inside a function body -----
            ins = TACInstruction(op, ins.result, ins.arg1, ins.arg2, ins.comment)
            post: List[TACInstruction] = []

            if method_class is not None:
                skip_arg1 = op == TACOp.STORE_MEMBER
                skip_arg2 = op == TACOp.LOAD_MEMBER
                reads_result = op not in _WRITES_RESULT

                for attr in ("arg1", "arg2"):
                    operand = getattr(ins, attr)
                    if (attr == "arg1" and skip_arg1) or (attr == "arg2" and skip_arg2):
                        continue
                    if is_field(operand):
                        temp = self._new_object_temp()
                        out.append(TACInstruction(
                            TACOp.LOAD_MEMBER, result=temp, arg1=self_operand,
                            arg2=member_offset(operand),
                        ))
                        setattr(ins, attr, temp)

                if reads_result and is_field(ins.result):
                    temp = self._new_object_temp()
                    out.append(TACInstruction(
                        TACOp.LOAD_MEMBER, result=temp, arg1=self_operand,
                        arg2=member_offset(ins.result),
                    ))
                    ins.result = temp
                elif not reads_result and is_field(ins.result):
                    offset = member_offset(ins.result)
                    if op == TACOp.ASSIGN:
                        out.append(TACInstruction(
                            TACOp.STORE_MEMBER, result=self_operand,
                            arg1=offset, arg2=ins.arg1,
                        ))
                        continue
                    temp = self._new_object_temp()
                    post.append(TACInstruction(
                        TACOp.STORE_MEMBER, result=self_operand,
                        arg1=offset, arg2=temp,
                    ))
                    ins.result = temp

            # Give named fields (unresolved by the TAC generator) an offset.
            if op == TACOp.LOAD_MEMBER and ins.arg2.kind == OperandKind.VAR:
                ins.arg2 = TACOperand(
                    OperandKind.CONST,
                    self._find_field_offset(class_of(ins.arg1), str(ins.arg2.value)),
                )
            if op == TACOp.STORE_MEMBER and ins.arg1.kind == OperandKind.VAR:
                ins.arg1 = TACOperand(
                    OperandKind.CONST,
                    self._find_field_offset(class_of(ins.result), str(ins.arg1.value)),
                )

            # Remember the class of objects so later accesses can be resolved.
            if op == TACOp.NEW and ins.result is not None:
                temp_class[str(ins.result.value)] = str(ins.arg1.value)
            if (
                op == TACOp.ASSIGN
                and ins.result is not None
                and ins.result.kind == OperandKind.VAR
                and ins.arg1 is not None
                and class_of(ins.arg1)
            ):
                var_class[str(ins.result.value)] = class_of(ins.arg1)

            out.append(ins)
            out.extend(post)

        return out

    # ------------------------------------------------------------------
    # Instruction handlers
    # ------------------------------------------------------------------
    def generate_object_instruction(self, instruction: TACInstruction) -> bool:
        handlers = {
            TACOp.NEW: self.handle_NEW,
            TACOp.LOAD_MEMBER: self.handle_LOAD_MEMBER,
            TACOp.STORE_MEMBER: self.handle_STORE_MEMBER,
        }
        handler = handlers.get(instruction.op)
        if handler is None:
            return False
        handler(instruction)
        return True

    def _store_register(self, register: str, operand: TACOperand) -> None:
        address = self._memory_address_of(operand)
        if isinstance(address, str) and address.startswith("$a"):
            self.emit("move", address, register)
        else:
            self.emit("sw", register, address)

    @staticmethod
    def _const_offset(operand: Optional[TACOperand]) -> int:
        if (
            operand is None
            or operand.kind != OperandKind.CONST
            or not isinstance(operand.value, int)
        ):
            raise ValueError("Object field access needs a constant byte offset")
        return int(operand.value)

    def handle_NEW(self, instruction: TACInstruction) -> None:
        """result = new Class: bump-allocate, set descriptor, write defaults."""
        class_name = str(instruction.arg1.value)
        if class_name not in self._classes():
            raise ValueError(f"Cannot allocate unknown class '{class_name}'")

        size = self.class_table.get_object_size(class_name)
        layout = self.class_table.get_layout(class_name)
        defaults = self.class_defaults(class_name)

        base, work = self._allocate_working_registers(2)
        try:
            self.emit("lw", base, "heap_ptr", comment=f"allocate {class_name}")
            self.emit("li", work, size + HEADER_SIZE)
            self.emit("add", work, base, work)
            self.emit("sw", work, "heap_ptr", comment="advance heap pointer")

            self.emit("la", work, class_label(class_name))
            self.emit("sw", work, f"0({base})", comment="class descriptor")
            self.emit("li", work, HEADER_SIZE)
            self.emit("add", base, base, work, comment="object -> first field")

            for field_name, offset in layout.items():
                self.emit("li", work, defaults.get(field_name, 0))
                self.emit("sw", work, f"{offset}({base})", comment=f"{field_name} default")

            self._store_register(base, instruction.result)
        finally:
            self.release_register(base)
            self.release_register(work)

    def handle_LOAD_MEMBER(self, instruction: TACInstruction) -> None:
        """result = *(object + offset)"""
        offset = self._const_offset(instruction.arg2)
        obj, value = self._allocate_working_registers(2)
        try:
            self._load_memory_value(instruction.arg1, obj)
            self.emit("lw", value, f"{offset}({obj})")
            self._store_register(value, instruction.result)
        finally:
            self.release_register(obj)
            self.release_register(value)

    def handle_STORE_MEMBER(self, instruction: TACInstruction) -> None:
        """*(object + offset) = value"""
        offset = self._const_offset(instruction.arg1)
        obj, value = self._allocate_working_registers(2)
        try:
            self._load_memory_value(instruction.result, obj)
            self._load_memory_value(instruction.arg2, value)
            self.emit("sw", value, f"{offset}({obj})")
        finally:
            self.release_register(obj)
            self.release_register(value)

    handle_new = handle_NEW
    handle_load_member = handle_LOAD_MEMBER
    handle_store_member = handle_STORE_MEMBER

    # ------------------------------------------------------------------
    # Method calls: dynamic dispatch through the class descriptor
    # ------------------------------------------------------------------
    def _dispatch_slot(self, callee: str) -> Optional[int]:
        if self.class_table is None or "." not in callee:
            return None
        class_name, _, method = callee.partition(".")
        if class_name not in self._classes() or method == class_name:
            return None
        slots = self.method_slots(class_name)
        return slots.index(method) if method in slots else None

    def _emit_call_jump(
        self, callee: str, label: str, comment: Optional[str] = None
    ) -> None:
        """Virtual call for methods ($a0 already holds the receiver),
        plain `jal` for functions and constructors."""
        slot = self._dispatch_slot(callee)
        if slot is None:
            self.emit("jal", label, comment=comment)
            return
        target = self.allocate_register()
        try:
            self.emit("lw", target, f"-{HEADER_SIZE}($a0)", comment="receiver's class descriptor")
            self.emit(
                "lw", target, f"{DESCRIPTOR_HEADER_SIZE + WORD * slot}({target})",
                comment=f"vtable slot {slot}: {callee.partition('.')[2]}",
            )
            self.emit("jalr", target, comment=comment)
        finally:
            self.release_register(target)