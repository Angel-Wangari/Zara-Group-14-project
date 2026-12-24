"""Bottom-up syntax-directed translation for the Zara AST.

The translator uses a visitor dispatch pattern like SemanticAnalyzer, but each
visit synthesises attributes from its child nodes and returns them to its
parent. Generated instructions use a simple three-address-code notation.
"""

from typing import Any, Optional

from src.lexer.tokens import TokenType
from src.parser.ast_nodes import (
    AssignStmt, BinaryExpr, Block, CallExpr, ClassDecl, DoWhileStmt,
    ExprStmt, ForStmt, FuncDecl, IfStmt, IndexExpr, LiteralExpr,
    MemberExpr, NewExpr, Node, Program, ReturnStmt, UnaryExpr,
    VarDecl, VariableExpr,
)
from src.translation.attributes import SynthesizedAttributes
from src.translation.helpers import InstructionEmitter, LabelGenerator, TempGenerator


class SDTTranslator:
    """Translate Zara AST nodes into three-address instructions.

    `scope_manager` and `symbol_table` are optional references reserved for
    integration with the semantic-analysis components. Translation does not
    mutate or depend on them unless a later integration explicitly adds that
    behaviour.
    """

    def __init__(self, scope_manager=None, symbol_table=None) -> None:
        self.scope_manager = scope_manager
        self.symbol_table = symbol_table
        self.temps = TempGenerator()
        self.labels = LabelGenerator()
        self.emitter = InstructionEmitter()

    def translate(self, node: Node) -> SynthesizedAttributes:
        """Translate a node and return its synthesised attributes."""
        if not isinstance(node, Node):
            raise TypeError("translate() expects an AST Node")
        self.temps.reset()
        self.labels.reset()
        self.emitter.clear()
        result = self.visit(node)
        self.emitter.extend(result.code)
        return result

    def visit(self, node: Node) -> SynthesizedAttributes:
        if not isinstance(node, Node):
            raise TypeError("visit() expects an AST Node")
        visitor = getattr(self, f"visit_{type(node).__name__}", self.generic_visit)
        return visitor(node)

    def generic_visit(self, node: Node) -> SynthesizedAttributes:
        """Bottom-up fallback: visit children in dataclass/source-field order."""
        from dataclasses import fields, is_dataclass

        if not is_dataclass(node):
            raise TypeError(f"Unsupported AST node: {type(node).__name__}")
        result = SynthesizedAttributes()
        for ast_field in fields(node):
            value = getattr(node, ast_field.name)
            if isinstance(value, Node):
                result.extend(self.visit(value))
            elif isinstance(value, (list, tuple)):
                for item in value:
                    if isinstance(item, Node):
                        result.extend(self.visit(item))
        return result

    def _visit_optional(self, node: Optional[Node]) -> SynthesizedAttributes:
        return self.visit(node) if node is not None else SynthesizedAttributes()

    def _combine(self, *children: SynthesizedAttributes) -> SynthesizedAttributes:
        result = SynthesizedAttributes()
        for child in children:
            result.extend(child)
        return result

    @staticmethod
    def _operand(node: Node, attributes: SynthesizedAttributes) -> str:
        if attributes.place is not None:
            return attributes.place
        if isinstance(node, LiteralExpr):
            return repr(node.value)
        if isinstance(node, VariableExpr):
            return node.name
        return "<value>"

    @staticmethod
    def _operator(node) -> str:
        return getattr(node, "lexeme", str(node))

    def visit_Program(self, node: Program) -> SynthesizedAttributes:
        result = SynthesizedAttributes()
        for declaration in node.declarations:
            result.extend(self.visit(declaration))
        return result

    def visit_Block(self, node: Block) -> SynthesizedAttributes:
        result = SynthesizedAttributes()
        for statement in node.statements:
            result.extend(self.visit(statement))
        return result

    def visit_LiteralExpr(self, node: LiteralExpr) -> SynthesizedAttributes:
        return SynthesizedAttributes(place=repr(node.value), type_name=self._literal_type(node.value))

    def visit_VariableExpr(self, node: VariableExpr) -> SynthesizedAttributes:
        return SynthesizedAttributes(place=node.name)

    def visit_UnaryExpr(self, node: UnaryExpr) -> SynthesizedAttributes:
        operand = self.visit(node.operand)
        result = SynthesizedAttributes()
        result.extend(operand)
        place = self.temps.new_temp()
        result.emit(f"{place} = {self._operator(node.operator)}{self._operand(node.operand, operand)}")
        result.place = place
        result.type_name = operand.type_name
        return result

    def visit_BinaryExpr(self, node: BinaryExpr) -> SynthesizedAttributes:
        left = self.visit(node.left)
        right = self.visit(node.right)
        result = self._combine(left, right)
        place = self.temps.new_temp()
        operator = self._operator(node.operator)
        result.emit(
            f"{place} = {self._operand(node.left, left)} {operator} "
            f"{self._operand(node.right, right)}"
        )
        result.place = place
        if operator in ("==", ">"):
            result.type_name = "boolean"
        elif left.type_name == "float" or right.type_name == "float" or operator == "/":
            result.type_name = "float"
        else:
            result.type_name = left.type_name or right.type_name
        return result

    def visit_IndexExpr(self, node: IndexExpr) -> SynthesizedAttributes:
        target = self.visit(node.target)
        index = self.visit(node.index)
        result = self._combine(target, index)
        place = self.temps.new_temp()
        result.emit(
            f"{place} = {self._operand(node.target, target)}"
            f"[{self._operand(node.index, index)}]"
        )
        result.place = place
        return result

    def visit_MemberExpr(self, node: MemberExpr) -> SynthesizedAttributes:
        obj = self.visit(node.obj)
        result = SynthesizedAttributes()
        result.extend(obj)
        result.place = f"{self._operand(node.obj, obj)}.{node.member.lexeme}"
        return result

    def visit_CallExpr(self, node: CallExpr) -> SynthesizedAttributes:
        callee = self.visit(node.callee)
        result = SynthesizedAttributes()
        result.extend(callee)
        arguments = []
        for argument in node.arguments:
            argument_attributes = self.visit(argument)
            result.extend(argument_attributes)
            arguments.append(self._operand(argument, argument_attributes))
        for argument in arguments:
            result.emit(f"param {argument}")
        callee_name = self._operand(node.callee, callee)
        place = self.temps.new_temp()
        result.emit(f"{place} = call {callee_name}, {len(arguments)}")
        result.place = place
        return result

    def visit_NewExpr(self, node: NewExpr) -> SynthesizedAttributes:
        result = SynthesizedAttributes()
        arguments = []
        for argument in node.arguments:
            attrs = self.visit(argument)
            result.extend(attrs)
            arguments.append(self._operand(argument, attrs))
        for argument in arguments:
            result.emit(f"param {argument}")
        place = self.temps.new_temp()
        result.emit(f"{place} = new {node.class_name.lexeme}")
        result.place = place
        result.type_name = node.class_name.lexeme
        return result

    def visit_AssignStmt(self, node: AssignStmt) -> SynthesizedAttributes:
        target = self.visit(node.target)
        value = self.visit(node.value)
        result = self._combine(target, value)
        result.emit(f"{self._operand(node.target, target)} = {self._operand(node.value, value)}")
        return result

    def visit_ExprStmt(self, node: ExprStmt) -> SynthesizedAttributes:
        return self.visit(node.expression)

    def visit_VarDecl(self, node: VarDecl) -> SynthesizedAttributes:
        result = SynthesizedAttributes()
        type_name = node.var_type.lexeme
        name = node.name.lexeme
        result.emit(f"declare {type_name} {name}")
        if node.array_size is not None:
            size = self.visit(node.array_size)
            result.extend(size)
            result.emit(f"{name}.size = {self._operand(node.array_size, size)}")
        if node.initializer is not None:
            initializer = self.visit(node.initializer)
            result.extend(initializer)
            result.emit(f"{name} = {self._operand(node.initializer, initializer)}")
        return result

    def visit_IfStmt(self, node: IfStmt) -> SynthesizedAttributes:
        condition = self.visit(node.condition)
        then_code = self.visit(node.then_block)
        else_code = self._visit_optional(node.else_block)
        result = SynthesizedAttributes()
        result.extend(condition)
        then_label = self.labels.new_label()
        else_label = self.labels.new_label() if node.else_block is not None else None
        end_label = self.labels.new_label()
        condition_place = self._operand(node.condition, condition)
        result.emit(f"if {condition_place} goto {then_label}")
        result.emit(f"goto {else_label or end_label}")
        result.emit(f"{then_label}:")
        result.extend(then_code)
        if else_label is not None:
            result.emit(f"goto {end_label}")
            result.emit(f"{else_label}:")
            result.extend(else_code)
        result.emit(f"{end_label}:")
        return result

    def visit_ForStmt(self, node: ForStmt) -> SynthesizedAttributes:
        result = SynthesizedAttributes()
        if node.init is not None:
            result.extend(self.visit(node.init))
        test_label = self.labels.new_label()
        body_label = self.labels.new_label()
        update_label = self.labels.new_label()
        end_label = self.labels.new_label()
        result.emit(f"{test_label}:")
        if node.condition is not None:
            condition = self.visit(node.condition)
            result.extend(condition)
            result.emit(f"if {self._operand(node.condition, condition)} goto {body_label}")
            result.emit(f"goto {end_label}")
        else:
            result.emit(f"goto {body_label}")
        result.emit(f"{body_label}:")
        result.extend(self.visit(node.body))
        result.emit(f"{update_label}:")
        if node.update is not None:
            result.extend(self.visit(node.update))
        result.emit(f"goto {test_label}")
        result.emit(f"{end_label}:")
        return result

    def visit_DoWhileStmt(self, node: DoWhileStmt) -> SynthesizedAttributes:
        result = SynthesizedAttributes()
        body_label = self.labels.new_label()
        condition_label = self.labels.new_label()
        result.emit(f"{body_label}:")
        result.extend(self.visit(node.body))
        result.emit(f"{condition_label}:")
        condition = self.visit(node.condition)
        result.extend(condition)
        result.emit(f"if {self._operand(node.condition, condition)} goto {body_label}")
        return result

    def visit_ReturnStmt(self, node: ReturnStmt) -> SynthesizedAttributes:
        if node.value is None:
            return SynthesizedAttributes(code=["return"])
        value = self.visit(node.value)
        result = SynthesizedAttributes()
        result.extend(value)
        result.emit(f"return {self._operand(node.value, value)}")
        return result

    def visit_FuncDecl(self, node: FuncDecl) -> SynthesizedAttributes:
        result = SynthesizedAttributes(code=[f"func {node.name.lexeme}:"])
        parameters = ", ".join(parameter.name.lexeme for parameter in node.params)
        result.emit(f"begin_function {node.name.lexeme}({parameters})")
        result.extend(self.visit(node.body))
        result.emit(f"end_function {node.name.lexeme}")
        return result

    def visit_ClassDecl(self, node: ClassDecl) -> SynthesizedAttributes:
        parent = f" extends {node.parent.lexeme}" if node.parent is not None else ""
        result = SynthesizedAttributes(code=[f"class {node.name.lexeme}{parent}:"])
        for member in node.members:
            result.extend(self.visit(member))
        result.emit(f"end_class {node.name.lexeme}")
        return result

    @staticmethod
    def _literal_type(value: Any) -> str:
        if isinstance(value, bool):
            return "boolean"
        if isinstance(value, int):
            return "integer"
        if isinstance(value, float):
            return "float"
        if isinstance(value, str):
            return "string"
        return "unknown"

    def get_code(self) -> list[str]:
        """Return the most recently translated instruction sequence."""
        return self.emitter.get_code()

    def format_code(self) -> str:
        """Return the most recently translated code as formatted text."""
        return self.emitter.format()
