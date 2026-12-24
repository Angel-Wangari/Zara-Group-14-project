"""Three-Address Code (TAC) data structures and base AST-to-TAC generator.

Week 7 implementation:
1. TACOperand & TACInstruction data structures
2. Base TACGenerator class with temp/label generators and helper emitters
3. Bottom-up AST traversal architecture outputting a clean list of TACInstruction
"""

from dataclasses import dataclass, fields, is_dataclass
from enum import Enum
from typing import Any, List, Optional, Union

from src.parser.ast_nodes import MemberExpr, Node, VariableExpr


class TACOp(str, Enum):
    """Canonical Three-Address Code opcodes."""

    # Arithmetic
    ADD = "ADD"
    SUB = "SUB"
    MUL = "MUL"
    DIV = "DIV"
    MOD = "MOD"

    # Relational
    EQ = "EQ"
    NE = "NE"
    LT = "LT"
    LE = "LE"
    GT = "GT"
    GE = "GE"

    # Logical & Unary
    AND = "AND"
    OR = "OR"
    NOT = "NOT"
    NEG = "NEG"

    # Copy / Assignment
    ASSIGN = "ASSIGN"

    # Control Flow
    LABEL = "LABEL"
    GOTO = "GOTO"
    IF_TRUE = "IF_TRUE"
    IF_FALSE = "IF_FALSE"

    # Functions
    FUNC_BEGIN = "FUNC_BEGIN"
    FUNC_END = "FUNC_END"
    PARAM_DECL = "PARAM_DECL"
    PARAM = "PARAM"
    CALL = "CALL"
    RETURN = "RETURN"

    # Memory / Collections / Objects
    ARRAY_ALLOC = "ARRAY_ALLOC"
    LOAD_INDEX = "LOAD_INDEX"
    STORE_INDEX = "STORE_INDEX"
    LOAD_MEMBER = "LOAD_MEMBER"
    STORE_MEMBER = "STORE_MEMBER"
    NEW = "NEW"

    # Classes
    CLASS_BEGIN = "CLASS_BEGIN"
    CLASS_END = "CLASS_END"


class OperandKind(str, Enum):
    """Kind of operand in a TACInstruction."""

    TEMP = "temp"
    VAR = "var"
    CONST = "const"
    LABEL = "label"
    FUNC = "func"
    TYPE = "type"


@dataclass(frozen=True)
class TACOperand:
    """Represents an operand in a Three-Address Code instruction."""

    kind: OperandKind
    value: Any

    def __str__(self) -> str:
        if self.kind == OperandKind.CONST:
            if isinstance(self.value, str):
                return f'"{self.value}"'
            if isinstance(self.value, bool):
                return "true" if self.value else "false"
            if self.value is None:
                return "null"
        return str(self.value)


def _lexeme(value: Any) -> str:
    """Extract the string name/operator from a Token or plain string."""
    if hasattr(value, "lexeme"):
        return str(value.lexeme)
    if hasattr(value, "value"):
        return str(value.value)
    return str(value)


def _as_operand(value: Union[TACOperand, str, int, float, bool, None], default_kind: OperandKind = OperandKind.VAR) -> Optional[TACOperand]:
    """Coerce a raw Python value or TACOperand into a TACOperand (or None)."""
    if value is None:
        return None
    if isinstance(value, TACOperand):
        return value
    if isinstance(value, (int, float, bool)):
        return TACOperand(OperandKind.CONST, value)
    return TACOperand(default_kind, value)


_BINARY_SYMBOL = {
    TACOp.ADD: "+",
    TACOp.SUB: "-",
    TACOp.MUL: "*",
    TACOp.DIV: "/",
    TACOp.MOD: "%",
    TACOp.EQ: "==",
    TACOp.NE: "!=",
    TACOp.LT: "<",
    TACOp.LE: "<=",
    TACOp.GT: ">",
    TACOp.GE: ">=",
    TACOp.AND: "&&",
    TACOp.OR: "||",
}

_OP_STR_TO_TAC_OP = {
    "+": TACOp.ADD,
    "-": TACOp.SUB,
    "*": TACOp.MUL,
    "/": TACOp.DIV,
    "%": TACOp.MOD,
    "==": TACOp.EQ,
    "!=": TACOp.NE,
    "<": TACOp.LT,
    "<=": TACOp.LE,
    ">": TACOp.GT,
    ">=": TACOp.GE,
    "&&": TACOp.AND,
    "||": TACOp.OR,
}


@dataclass
class TACInstruction:
    """A single Three-Address Code instruction."""

    op: TACOp
    result: Optional[TACOperand] = None
    arg1: Optional[TACOperand] = None
    arg2: Optional[TACOperand] = None
    comment: Optional[str] = None

    def format(self) -> str:
        """Render the instruction in human-readable TAC notation."""
        if self.op == TACOp.LABEL:
            line = f"{self.result}:"
        elif self.op == TACOp.GOTO:
            line = f"goto {self.result}"
        elif self.op == TACOp.IF_TRUE:
            line = f"ifTrue {self.arg1} goto {self.result}"
        elif self.op == TACOp.IF_FALSE:
            line = f"ifFalse {self.arg1} goto {self.result}"
        elif self.op == TACOp.ASSIGN:
            line = f"{self.result} = {self.arg1}"
        elif self.op in _BINARY_SYMBOL:
            sym = _BINARY_SYMBOL[self.op]
            line = f"{self.result} = {self.arg1} {sym} {self.arg2}"
        elif self.op == TACOp.NEG:
            line = f"{self.result} = -{self.arg1}"
        elif self.op == TACOp.NOT:
            line = f"{self.result} = !{self.arg1}"
        elif self.op == TACOp.PARAM:
            line = f"param {self.arg1}"
        elif self.op == TACOp.PARAM_DECL:
            line = f"param_decl {self.arg1} {self.result}"
        elif self.op == TACOp.CALL:
            if self.result is not None:
                line = f"{self.result} = call {self.arg1}, {self.arg2}"
            else:
                line = f"call {self.arg1}, {self.arg2}"
        elif self.op == TACOp.RETURN:
            line = f"return {self.arg1}" if self.arg1 is not None else "return"
        elif self.op == TACOp.FUNC_BEGIN:
            line = f"func_begin {self.arg1}"
        elif self.op == TACOp.FUNC_END:
            line = f"func_end {self.arg1}"
        elif self.op == TACOp.CLASS_BEGIN:
            line = f"class_begin {self.arg1}"
        elif self.op == TACOp.CLASS_END:
            line = f"class_end {self.arg1}"
        elif self.op == TACOp.ARRAY_ALLOC:
            line = f"{self.result} = alloc_array {self.arg1}, {self.arg2}"
        elif self.op == TACOp.LOAD_INDEX:
            line = f"{self.result} = {self.arg1}[{self.arg2}]"
        elif self.op == TACOp.STORE_INDEX:
            line = f"{self.result}[{self.arg1}] = {self.arg2}"
        elif self.op == TACOp.LOAD_MEMBER:
            if self.arg2 is not None and self.arg2.kind == OperandKind.CONST:
                line = f"{self.result} = *({self.arg1} + {self.arg2})"
            else:
                line = f"{self.result} = {self.arg1}.{self.arg2}"
        elif self.op == TACOp.STORE_MEMBER:
            if self.arg1 is not None and self.arg1.kind == OperandKind.CONST:
                line = f"*({self.result} + {self.arg1}) = {self.arg2}"
            else:
                line = f"{self.result}.{self.arg1} = {self.arg2}"
        elif self.op == TACOp.NEW:
            if self.arg2 is not None:
                line = f"{self.result} = new {self.arg1}, {self.arg2}"
            else:
                line = f"{self.result} = new {self.arg1}"
        else:
            parts = [str(self.op.value)]
            if self.result is not None:
                parts.append(str(self.result))
            if self.arg1 is not None:
                parts.append(str(self.arg1))
            if self.arg2 is not None:
                parts.append(str(self.arg2))
            line = " ".join(parts)

        if self.comment:
            return f"{line}  # {self.comment}"
        return line

    def __str__(self) -> str:
        return self.format()


class TACGenerator:
    """Base Three-Address Code generator with bottom-up AST traversal."""

    def __init__(self) -> None:
        self._temp_counter: int = 0
        self._label_counter: int = 0
        self.instructions: List[TACInstruction] = []
        self._current_class: Optional[str] = None

    def reset(self) -> None:
        """Reset temporary/label counters and clear emitted instructions."""
        self._temp_counter = 0
        self._label_counter = 0
        self.instructions.clear()
        self._current_class = None

    def new_temp(self) -> TACOperand:
        """Allocate and return a fresh temporary operand (t0, t1, ...)."""
        operand = TACOperand(OperandKind.TEMP, f"t{self._temp_counter}")
        self._temp_counter += 1
        return operand

    def new_label(self, prefix: str = "L") -> TACOperand:
        """Allocate and return a fresh label operand (L0, L1, ...)."""
        operand = TACOperand(OperandKind.LABEL, f"{prefix}{self._label_counter}")
        self._label_counter += 1
        return operand

    # ------------------------------------------------------------------
    # Helper emitters
    # ------------------------------------------------------------------

    def emit(
        self,
        op: TACOp,
        result: Optional[Union[TACOperand, str, int, float, bool]] = None,
        arg1: Optional[Union[TACOperand, str, int, float, bool]] = None,
        arg2: Optional[Union[TACOperand, str, int, float, bool]] = None,
        comment: Optional[str] = None,
    ) -> TACInstruction:
        """Create, append, and return a TACInstruction."""
        instr = TACInstruction(
            op=op,
            result=_as_operand(result),
            arg1=_as_operand(arg1),
            arg2=_as_operand(arg2),
            comment=comment,
        )
        self.instructions.append(instr)
        return instr

    def emit_assign(
        self,
        dest: Union[TACOperand, str],
        src: Union[TACOperand, str, int, float, bool],
        comment: Optional[str] = None,
    ) -> TACInstruction:
        return self.emit(TACOp.ASSIGN, result=dest, arg1=src, comment=comment)

    def emit_binary(
        self,
        op: TACOp,
        dest: Union[TACOperand, str],
        left: Union[TACOperand, str, int, float, bool],
        right: Union[TACOperand, str, int, float, bool],
        comment: Optional[str] = None,
    ) -> TACInstruction:
        return self.emit(op, result=dest, arg1=left, arg2=right, comment=comment)

    def emit_unary(
        self,
        op: TACOp,
        dest: Union[TACOperand, str],
        operand: Union[TACOperand, str, int, float, bool],
        comment: Optional[str] = None,
    ) -> TACInstruction:
        return self.emit(op, result=dest, arg1=operand, comment=comment)

    def emit_label(self, label: Union[TACOperand, str]) -> TACInstruction:
        lbl = _as_operand(label, OperandKind.LABEL)
        return self.emit(TACOp.LABEL, result=lbl)

    def emit_goto(self, label: Union[TACOperand, str]) -> TACInstruction:
        lbl = _as_operand(label, OperandKind.LABEL)
        return self.emit(TACOp.GOTO, result=lbl)

    def emit_if_false(
        self,
        cond: Union[TACOperand, str, bool],
        label: Union[TACOperand, str],
    ) -> TACInstruction:
        lbl = _as_operand(label, OperandKind.LABEL)
        return self.emit(TACOp.IF_FALSE, result=lbl, arg1=cond)

    def emit_if_true(
        self,
        cond: Union[TACOperand, str, bool],
        label: Union[TACOperand, str],
    ) -> TACInstruction:
        lbl = _as_operand(label, OperandKind.LABEL)
        return self.emit(TACOp.IF_TRUE, result=lbl, arg1=cond)

    def emit_param(self, arg: Union[TACOperand, str, int, float, bool]) -> TACInstruction:
        return self.emit(TACOp.PARAM, arg1=arg)

    def emit_call(
        self,
        dest: Optional[Union[TACOperand, str]],
        func_name: Union[TACOperand, str],
        arg_count: int,
    ) -> TACInstruction:
        fn = _as_operand(func_name, OperandKind.FUNC)
        count = TACOperand(OperandKind.CONST, arg_count)
        return self.emit(TACOp.CALL, result=dest, arg1=fn, arg2=count)

    def emit_return(
        self, value: Optional[Union[TACOperand, str, int, float, bool]] = None
    ) -> TACInstruction:
        return self.emit(TACOp.RETURN, arg1=value)

    def get_instructions(self) -> List[TACInstruction]:
        """Return the list of emitted TAC instructions."""
        return list(self.instructions)

    def format_instructions(self) -> str:
        """Return all emitted TAC instructions as newline-separated text."""
        return "\n".join(instr.format() for instr in self.instructions)

    # ------------------------------------------------------------------
    # Bottom-up AST traversal architecture
    # ------------------------------------------------------------------

    def generate(self, node: Node) -> List[TACInstruction]:
        """Traverse an AST rooted at `node` bottom-up and return TAC instructions."""
        if not isinstance(node, Node):
            raise TypeError("generate() expects an AST Node")
        self.reset()
        self.visit(node)
        return self.get_instructions()

    def visit(self, node: Node) -> Optional[TACOperand]:
        """Dispatch to `visit_<NodeClass>` or fall back to `generic_visit`."""
        if not isinstance(node, Node):
            raise TypeError("visit() expects an AST Node")
        visitor = getattr(self, f"visit_{type(node).__name__}", self.generic_visit)
        return visitor(node)

    def generic_visit(self, node: Node) -> Optional[TACOperand]:
        """Bottom-up fallback: visit child Nodes in dataclass field order."""
        if not is_dataclass(node):
            raise TypeError(f"Unsupported AST node: {type(node).__name__}")
        last_result: Optional[TACOperand] = None
        for ast_field in fields(node):
            value = getattr(node, ast_field.name)
            if isinstance(value, Node):
                last_result = self.visit(value)
            elif isinstance(value, (list, tuple)):
                for item in value:
                    if isinstance(item, Node):
                        last_result = self.visit(item)
        return last_result

    # ------------------------------------------------------------------
    # Core AST node visitors (bottom-up)
    # ------------------------------------------------------------------

    def visit_Program(self, node: Any) -> Optional[TACOperand]:
        for decl in getattr(node, "declarations", []):
            self.visit(decl)
        return None

    def visit_Block(self, node: Any) -> Optional[TACOperand]:
        for stmt in getattr(node, "statements", []):
            self.visit(stmt)
        return None

    def visit_LiteralExpr(self, node: Any) -> TACOperand:
        return TACOperand(OperandKind.CONST, node.value)

    def visit_VariableExpr(self, node: Any) -> TACOperand:
        return TACOperand(OperandKind.VAR, _lexeme(node.name))

    def visit_BinaryExpr(self, node: Any) -> TACOperand:
        left = self.visit(node.left)
        right = self.visit(node.right)
        dest = self.new_temp()
        op_key = _lexeme(node.operator)
        tac_op = _OP_STR_TO_TAC_OP.get(op_key, TACOp.ADD)
        self.emit_binary(tac_op, dest, left, right)
        return dest

    def visit_UnaryExpr(self, node: Any) -> TACOperand:
        operand = self.visit(node.operand)
        dest = self.new_temp()
        op_key = _lexeme(node.operator)
        tac_op = TACOp.NOT if op_key in ("!", "not") else TACOp.NEG
        self.emit_unary(tac_op, dest, operand)
        return dest

    def visit_VarDecl(self, node: Any) -> Optional[TACOperand]:
        var_op = TACOperand(OperandKind.VAR, _lexeme(node.name))
        if getattr(node, "initializer", None) is not None:
            init_val = self.visit(node.initializer)
            self.emit_assign(var_op, init_val)
        return var_op

    def visit_AssignStmt(self, node: Any) -> Optional[TACOperand]:
        val = self.visit(node.value)
        target = node.target
        if hasattr(target, "name"):
            self.emit_assign(TACOperand(OperandKind.VAR, _lexeme(target.name)), val)
        else:
            target_op = self.visit(target)
            self.emit_assign(target_op, val)
        return None

    def visit_ExprStmt(self, node: Any) -> Optional[TACOperand]:
        self.visit(node.expression)
        return None

    def visit_ReturnStmt(self, node: Any) -> Optional[TACOperand]:
        val = self.visit(node.value) if getattr(node, "value", None) is not None else None
        self.emit_return(val)
        return None

    def visit_CallExpr(self, node: Any) -> TACOperand:
        args = getattr(node, "arguments", [])
        evaluated_args = [self.visit(arg) for arg in args]
        callee_name = self._callable_name(node.callee)
        for arg_op in evaluated_args:
            self.emit_param(arg_op)
        dest = self.new_temp()
        self.emit_call(dest, callee_name, len(evaluated_args))
        return dest

    def _callable_name(self, callee: Node) -> str:
        if isinstance(callee, VariableExpr):
            return _lexeme(callee.name)
        if isinstance(callee, MemberExpr):
            if isinstance(callee.obj, (VariableExpr, MemberExpr)):
                receiver = self._callable_name(callee.obj)
            else:
                receiver_operand = self.visit(callee.obj)
                if receiver_operand is None:
                    raise ValueError(
                        f"Unsupported method receiver: {type(callee.obj).__name__}"
                    )
                receiver = str(receiver_operand)
            return f"{receiver}.{_lexeme(callee.member)}"
        raise ValueError(f"Unsupported call target: {type(callee).__name__}")

    def visit_IfStmt(self, node: Any) -> Optional[TACOperand]:
        cond = self.visit(node.condition)
        else_label = self.new_label()
        end_label = self.new_label()

        self.emit_if_false(cond, else_label)
        self.visit(node.then_block)
        if getattr(node, "else_block", None) is not None:
            self.emit_goto(end_label)
            self.emit_label(else_label)
            self.visit(node.else_block)
            self.emit_label(end_label)
        else:
            self.emit_label(else_label)
        return None

    def visit_FuncDecl(self, node: Any) -> Optional[TACOperand]:
        func_name = _lexeme(node.name)
        if self._current_class is not None:
            func_name = f"{self._current_class}.{func_name}"
        fn_op = TACOperand(OperandKind.FUNC, func_name)
        self.emit(TACOp.FUNC_BEGIN, arg1=fn_op)
        for param in getattr(node, "params", []):
            param_type = TACOperand(OperandKind.TYPE, _lexeme(param.param_type))
            param_name = TACOperand(OperandKind.VAR, _lexeme(param.name))
            self.emit(TACOp.PARAM_DECL, result=param_name, arg1=param_type)
        if getattr(node, "body", None) is not None:
            self.visit(node.body)
        self.emit(TACOp.FUNC_END, arg1=fn_op)
        return None

    def visit_ClassDecl(self, node: Any) -> Optional[TACOperand]:
        class_name = _lexeme(node.name)
        class_op = TACOperand(OperandKind.TYPE, class_name)
        self.emit(TACOp.CLASS_BEGIN, arg1=class_op)
        previous_class = self._current_class
        self._current_class = class_name
        try:
            for member in getattr(node, "members", []):
                self.visit(member)
        finally:
            self._current_class = previous_class
        self.emit(TACOp.CLASS_END, arg1=class_op)
        return None
