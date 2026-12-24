"""Week 6 SDT extension for arithmetic/relational expressions, temp reuse,
symbol-table-backed assignments, and array/stack indexing hooks.

Builds on `src.translation.sdt.SDTTranslator` without modifying it.
"""

from typing import List, Optional, Set

from src.parser.ast_nodes import AssignStmt, BinaryExpr, IndexExpr, Node, UnaryExpr, VariableExpr
from src.semantic.errors import UndeclaredSymbolError
from src.symbol_table.symbol import DataType, Symbol
from src.translation.attributes import SynthesizedAttributes
from src.translation.sdt import SDTTranslator

ARITHMETIC_OPS = {"+", "-", "*", "/"}
RELATIONAL_OPS = {">", "<", ">=", "<=", "==", "!="}


class ExprSDTTranslator(SDTTranslator):
    """Extends SDTTranslator with temp reuse, symbol lookup, and indexing hooks."""

    def __init__(self, scope_manager=None, symbol_table=None, reuse_temps: bool = True) -> None:
        super().__init__(scope_manager=scope_manager, symbol_table=symbol_table)
        self.reuse_temps = reuse_temps
        self._free_temps: List[str] = []
        self._allocated_temps: Set[str] = set()

    def translate(self, node: Node) -> SynthesizedAttributes:
        self._free_temps.clear()
        self._allocated_temps.clear()
        return super().translate(node)

    # ---------- Temporary variable management ----------

    def _acquire_temp(self) -> str:
        if self.reuse_temps and self._free_temps:
            return self._free_temps.pop(0)
        temp = self.temps.new_temp()
        self._allocated_temps.add(temp)
        return temp

    def _release_if_temp(self, name: Optional[str]) -> None:
        if (
            self.reuse_temps
            and name is not None
            and name in self._allocated_temps
            and name not in self._free_temps
        ):
            self._free_temps.append(name)

    # ---------- Week 1/5 symbol lookup ----------

    def _lookup_symbol(self, name: str) -> Optional[Symbol]:
        if self.scope_manager is not None:
            return self.scope_manager.lookup(name)
        if self.symbol_table is not None and self.symbol_table.contains(name):
            return self.symbol_table.lookup(name)
        return None

    @staticmethod
    def _symbol_type_name(symbol: Optional[Symbol]) -> Optional[str]:
        if symbol is None or symbol.data_type is None:
            return None
        if isinstance(symbol.data_type, DataType):
            return symbol.data_type.value
        return str(symbol.data_type)

    # ---------- Visitors ----------

    def visit_VariableExpr(self, node: VariableExpr) -> SynthesizedAttributes:
        symbol = self._lookup_symbol(node.name)
        if (self.scope_manager is not None or self.symbol_table is not None) and symbol is None:
            raise UndeclaredSymbolError(node.name, node.token.line, node.token.column)
        return SynthesizedAttributes(
            place=node.name,
            type_name=self._symbol_type_name(symbol),
        )

    def visit_UnaryExpr(self, node: UnaryExpr) -> SynthesizedAttributes:
        operand = self.visit(node.operand)
        result = SynthesizedAttributes()
        result.extend(operand)
        op_place = self._operand(node.operand, operand)
        self._release_if_temp(operand.place)
        place = self._acquire_temp()
        result.emit(f"{place} = {self._operator(node.operator)}{op_place}")
        result.place = place
        result.type_name = operand.type_name
        return result

    def visit_BinaryExpr(self, node: BinaryExpr) -> SynthesizedAttributes:
        # Precedence is encoded in the AST; bottom-up traversal evaluates
        # higher-precedence children before emitting this parent operation.
        left = self.visit(node.left)
        right = self.visit(node.right)
        result = self._combine(left, right)

        left_op = self._operand(node.left, left)
        right_op = self._operand(node.right, right)
        self._release_if_temp(left.place)
        self._release_if_temp(right.place)

        place = self._acquire_temp()
        operator = self._operator(node.operator)
        result.emit(f"{place} = {left_op} {operator} {right_op}")
        result.place = place

        if operator in RELATIONAL_OPS:
            result.type_name = "boolean"
        elif operator in ARITHMETIC_OPS:
            if left.type_name == "float" or right.type_name == "float" or operator == "/":
                result.type_name = "float"
            else:
                result.type_name = left.type_name or right.type_name
        else:
            result.type_name = left.type_name or right.type_name
        return result

    def visit_IndexExpr(self, node: IndexExpr) -> SynthesizedAttributes:
        target = self.visit(node.target)
        index = self.visit(node.index)
        result = self._combine(target, index)

        target_op = self._operand(node.target, target)
        index_op = self._operand(node.index, index)
        self._release_if_temp(target.place)
        self._release_if_temp(index.place)

        place = self._acquire_temp()
        if target.type_name == "stack":
            result.emit(f"{place} = stack_get({target_op}, {index_op})")
        else:
            result.emit(f"{place} = {target_op}[{index_op}]")
        result.place = place
        return result

    def visit_AssignStmt(self, node: AssignStmt) -> SynthesizedAttributes:
        value = self.visit(node.value)
        value_op = self._operand(node.value, value)

        if isinstance(node.target, IndexExpr):
            arr_target = self.visit(node.target.target)
            arr_index = self.visit(node.target.index)
            result = self._combine(arr_target, arr_index, value)
            target_op = self._operand(node.target.target, arr_target)
            index_op = self._operand(node.target.index, arr_index)
            if arr_target.type_name == "stack":
                result.emit(f"stack_set({target_op}, {index_op}, {value_op})")
            else:
                result.emit(f"{target_op}[{index_op}] = {value_op}")
            self._release_if_temp(arr_target.place)
            self._release_if_temp(arr_index.place)
            self._release_if_temp(value.place)
            return result

        target = self.visit(node.target)
        result = self._combine(target, value)
        result.emit(f"{self._operand(node.target, target)} = {value_op}")
        self._release_if_temp(value.place)
        return result
