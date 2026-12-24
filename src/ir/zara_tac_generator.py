"""Integrated Zara TAC generator used by the compiler pipeline.

Combines the team's expression/assignment and control-flow visitors with the
base generator's function, call, return, class and method handling.
"""

from src.parser.ast_nodes import MemberExpr, NewExpr, VariableExpr
from src.ir.control_flow_tac import ControlFlowTACMixin
from src.ir.expression_tac import ExpressionTACMixin
from src.ir.tac_generator import OperandKind, TACGenerator, TACOp, TACOperand
from src.oop.class_table import ClassTable


class ZaraTACGenerator(ControlFlowTACMixin, ExpressionTACMixin, TACGenerator):
    """Complete TAC visitor assembled from the Week 7 implementation modules."""

    def __init__(self, class_table: ClassTable | None = None):
        super().__init__()
        self.class_table = class_table if class_table is not None else ClassTable()
        self._var_classes: dict[str, str] = {}
        self._temp_classes: dict[str, str] = {}

    def _resolve_expr_class(self, node, operand: TACOperand | None = None) -> str | None:
        if isinstance(node, VariableExpr):
            name = node.name if isinstance(node.name, str) else node.name.lexeme
            if name == "this" and self._current_class:
                return self._current_class
            return self._var_classes.get(name)
        if operand is not None and operand.kind == OperandKind.TEMP:
            return self._temp_classes.get(str(operand.value))
        return None

    def visit_UnaryExpr(self, node):
        # ExpressionTACMixin handles arithmetic negation. Preserve the base
        # generator's logical NOT support as well.
        if node.operator.lexeme == "!":
            return TACGenerator.visit_UnaryExpr(self, node)
        return ExpressionTACMixin.visit_UnaryExpr(self, node)

    def visit_ClassDecl(self, node):
        class_name = node.name.lexeme
        if class_name not in self.class_table.classes:
            self.class_table.register(node)
        return TACGenerator.visit_ClassDecl(self, node)

    def visit_VarDecl(self, node):
        kind = node.var_type.lexeme
        if kind in self.class_table.classes:
            self._var_classes[node.name.lexeme] = kind
        elif isinstance(getattr(node, "initializer", None), NewExpr):
            self._var_classes[node.name.lexeme] = node.initializer.class_name.lexeme
        return ExpressionTACMixin.visit_VarDecl(self, node)

    def visit_NewExpr(self, node):
        """Emit object allocation and optional constructor call for ``new ClassName(args)``."""
        class_name = node.class_name.lexeme
        evaluated_args = [self.visit(arg) for arg in getattr(node, "arguments", [])]
        destination = self.new_temp()
        self._temp_classes[str(destination.value)] = class_name

        size_op = (
            TACOperand(OperandKind.CONST, self.class_table.get_object_size(class_name))
            if class_name in self.class_table.classes
            else None
        )
        self.emit(
            TACOp.NEW,
            result=destination,
            arg1=TACOperand(OperandKind.TYPE, class_name),
            arg2=size_op,
        )

        has_ctor = (
            class_name in self.class_table.classes
            and self.class_table.get_constructor(class_name) is not None
        )
        if evaluated_args or has_ctor:
            self.emit_param(destination)
            for arg_op in evaluated_args:
                self.emit_param(arg_op)
            self.emit_call(None, f"{class_name}.{class_name}", len(evaluated_args) + 1)

        return destination

    def visit_CallExpr(self, node):
        if isinstance(node.callee, MemberExpr):
            receiver = self.visit(node.callee.obj)
            method_name = node.callee.member.lexeme
            evaluated_args = [self.visit(arg) for arg in getattr(node, "arguments", [])]

            class_name = self._resolve_expr_class(node.callee.obj, receiver)
            resolved_name = method_name
            if class_name and class_name in self.class_table.classes:
                found = self.class_table.lookup_method(class_name, method_name)
                if found:
                    resolved_name = f"{found[0]}.{method_name}"
                else:
                    resolved_name = f"{class_name}.{method_name}"

            self.emit_param(receiver)
            for arg_op in evaluated_args:
                self.emit_param(arg_op)
            dest = self.new_temp()
            self.emit_call(dest, resolved_name, len(evaluated_args) + 1)
            return dest

        return TACGenerator.visit_CallExpr(self, node)

    def visit_MemberExpr(self, node) -> TACOperand:
        obj = self.visit(node.obj)
        field_name = node.member.lexeme
        class_name = self._resolve_expr_class(node.obj, obj)
        offset = (
            self.class_table.get_field_offset(class_name, field_name)
            if (class_name and class_name in self.class_table.classes)
            else None
        )
        member_op = (
            TACOperand(OperandKind.CONST, offset)
            if offset is not None
            else TACOperand(OperandKind.VAR, field_name)
        )
        dest = self.new_temp()
        self.emit(TACOp.LOAD_MEMBER, result=dest, arg1=obj, arg2=member_op)
        return dest

    def visit_AssignStmt(self, node) -> None:
        target = node.target
        if hasattr(target, "member"):
            obj = self.visit(target.obj)
            value = self.visit(node.value)
            field_name = target.member.lexeme
            class_name = self._resolve_expr_class(target.obj, obj)
            offset = (
                self.class_table.get_field_offset(class_name, field_name)
                if (class_name and class_name in self.class_table.classes)
                else None
            )
            member_op = (
                TACOperand(OperandKind.CONST, offset)
                if offset is not None
                else TACOperand(OperandKind.VAR, field_name)
            )
            self.emit(TACOp.STORE_MEMBER, result=obj, arg1=member_op, arg2=value)
        else:
            ExpressionTACMixin.visit_AssignStmt(self, node)
            if hasattr(target, "name") and isinstance(node.value, NewExpr):
                self._var_classes[target.name] = node.value.class_name.lexeme
