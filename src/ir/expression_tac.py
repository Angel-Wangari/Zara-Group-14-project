from typing import List, NamedTuple

from src.parser.ast_nodes import Node
from src.ir.tac_generator import (
    _OP_STR_TO_TAC_OP,
    OperandKind,
    TACGenerator,
    TACInstruction,
    TACOp,
    TACOperand,
)


class ExprResult(NamedTuple):
    code: List[TACInstruction]
    place: TACOperand


class ExpressionTACMixin:
    """TAC for arithmetic and relational operators, assignment, array and member access.

    Put it before TACGenerator in the class bases so these visit methods win.
    """

    def translate_expression(self, node: Node) -> ExprResult:
        start = len(self.instructions)
        place = self.visit(node)
        return ExprResult(self.instructions[start:], place)

    def visit_BinaryExpr(self, node) -> TACOperand:
        left = self.visit(node.left)
        right = self.visit(node.right)
        symbol = node.operator.lexeme
        if symbol not in _OP_STR_TO_TAC_OP:
            raise ValueError(f"Unsupported binary operator {symbol!r}")
        dest = self.new_temp()
        self.emit_binary(_OP_STR_TO_TAC_OP[symbol], dest, left, right)
        return dest

    def visit_UnaryExpr(self, node) -> TACOperand:
        operand = self.visit(node.operand)
        if node.operator.lexeme != "-":
            raise ValueError(f"Unsupported unary operator {node.operator.lexeme!r}")
        dest = self.new_temp()
        self.emit_unary(TACOp.NEG, dest, operand)
        return dest

    def visit_IndexExpr(self, node) -> TACOperand:
        array = self.visit(node.target)
        index = self.visit(node.index)
        dest = self.new_temp()
        self.emit(TACOp.LOAD_INDEX, result=dest, arg1=array, arg2=index)
        return dest

    def visit_MemberExpr(self, node) -> TACOperand:
        obj = self.visit(node.obj)
        dest = self.new_temp()
        self.emit(TACOp.LOAD_MEMBER, result=dest, arg1=obj, arg2=self._member_operand(node))
        return dest

    def _member_operand(self, node) -> TACOperand:
        return TACOperand(OperandKind.VAR, node.member.lexeme)

    def visit_AssignStmt(self, node) -> None:
        target = node.target
        if hasattr(target, "index"):
            array = self.visit(target.target)
            index = self.visit(target.index)
            value = self.visit(node.value)
            self.emit(TACOp.STORE_INDEX, result=array, arg1=index, arg2=value)
        elif hasattr(target, "member"):
            obj = self.visit(target.obj)
            value = self.visit(node.value)
            self.emit(TACOp.STORE_MEMBER, result=obj, arg1=self._member_operand(target), arg2=value)
        else:
            value = self.visit(node.value)
            self.emit_assign(TACOperand(OperandKind.VAR, target.name), value)

    def visit_VarDecl(self, node) -> TACOperand:
        variable = TACOperand(OperandKind.VAR, node.name.lexeme)
        kind = node.var_type.lexeme
        if kind == "array":
            size = self.visit(node.array_size) if node.array_size is not None else 0
            self.emit(TACOp.ARRAY_ALLOC, result=variable,
                      arg1=TACOperand(OperandKind.TYPE, "any"), arg2=size)
        elif kind == "stack":
            self.emit(TACOp.NEW, result=variable, arg1=TACOperand(OperandKind.TYPE, "stack"))
        elif node.initializer is not None:
            self.emit_assign(variable, self.visit(node.initializer))
        return variable


class ExpressionTACGenerator(ExpressionTACMixin, TACGenerator):
    pass