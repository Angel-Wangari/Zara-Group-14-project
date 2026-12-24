"""Syntax-directed translation for functions, calls, returns, and scope metadata.

Builds on Angel's base SDTTranslator without modifying sdt.py, attributes.py,
or helpers.py. Uses optional Week 5 ScopeManager / Symbol metadata to
distinguish parameters from local and global variables.
"""

from typing import Dict, List, Optional

from src.parser.ast_nodes import (
    Block,
    CallExpr,
    ClassDecl,
    FuncDecl,
    MemberExpr,
    ReturnStmt,
    VarDecl,
    VariableExpr,
)
from src.translation.attributes import SynthesizedAttributes
from src.translation.sdt import SDTTranslator

try:
    from src.symbol_table.scope_manager import ScopeManager
    from src.symbol_table.symbol import Symbol
except ImportError:  # pragma: no cover - fallback when run with different sys.path
    ScopeManager = None
    Symbol = None


class FunctionSDTTranslator(SDTTranslator):
    """SDT rules for subprograms, calls, returns, and local/param tracking."""

    def __init__(self, scope_manager=None, symbol_table=None) -> None:
        if scope_manager is None and ScopeManager is not None:
            scope_manager = ScopeManager()
        super().__init__(scope_manager=scope_manager, symbol_table=symbol_table)
        self._current_function: Optional[str] = None
        self._current_class: Optional[str] = None
        self._return_types: Dict[str, str] = {}
        self.symbol_metadata: List[Dict[str, str]] = []

    def translate(self, node) -> SynthesizedAttributes:
        self._current_function = None
        self._current_class = None
        self._return_types.clear()
        self.symbol_metadata.clear()
        if self.scope_manager is None and ScopeManager is not None:
            self.scope_manager = ScopeManager()
        elif self.scope_manager is not None and ScopeManager is not None:
            # Reset to a clean global scope for each full translation run
            self.scope_manager = ScopeManager()
        return super().translate(node)

    # ---------- Scope / Symbol helpers (Week 5 integration) ----------

    def _enter_scope(self, label: str) -> bool:
        if self.scope_manager is not None and hasattr(self.scope_manager, "enter_scope"):
            self.scope_manager.enter_scope(label)
            return True
        return False

    def _exit_scope(self, entered: bool) -> None:
        if entered and self.scope_manager is not None and hasattr(self.scope_manager, "exit_scope"):
            self.scope_manager.exit_scope()

    def _current_scope_label(self) -> str:
        if self.scope_manager is not None:
            scope = getattr(self.scope_manager, "current_scope", None)
            if scope is not None:
                return getattr(scope, "name", "global")
        if self._current_function:
            return f"function:{self._current_function}"
        if self._current_class:
            return f"class:{self._current_class}"
        return "global"

    def _record_symbol(self, name: str, data_type: str, kind: str, line: int = 0) -> None:
        scope_label = self._current_scope_label()
        self.symbol_metadata.append({
            "name": name,
            "type": data_type,
            "kind": kind,  # "parameter", "local", or "global"
            "scope": scope_label,
        })
        if self.scope_manager is None or Symbol is None:
            return
        if not hasattr(self.scope_manager, "define"):
            return
        sym_kind = "parameter" if kind == "parameter" else "variable"
        try:
            symbol = Symbol(
                name=name,
                data_type=self._normalize_type(data_type),
                kind=sym_kind,
                scope=scope_label,
                line_declared=line,
            )
            self.scope_manager.define(symbol)
        except Exception:
            # Avoid crashing translation if a symbol already exists or type is custom
            pass

    def _lookup_symbol_kind(self, name: str) -> str:
        if self.scope_manager is not None and hasattr(self.scope_manager, "lookup"):
            sym = self.scope_manager.lookup(name)
            if sym is not None:
                if getattr(sym, "kind", None) == "parameter":
                    return "parameter"
                if getattr(sym, "scope", "global") == "global":
                    return "global"
                return "local"
        return "unknown"

    @staticmethod
    def _normalize_type(raw_type: str) -> str:
        mapping = {"int": "integer", "bool": "boolean"}
        return mapping.get(raw_type, raw_type)

    # ---------- Declarations & Scopes ----------

    def visit_ClassDecl(self, node: ClassDecl) -> SynthesizedAttributes:
        prev_class = self._current_class
        self._current_class = node.name.lexeme
        entered = self._enter_scope(f"class:{node.name.lexeme}")
        try:
            return super().visit_ClassDecl(node)
        finally:
            self._exit_scope(entered)
            self._current_class = prev_class

    def visit_Block(self, node: Block) -> SynthesizedAttributes:
        entered = self._enter_scope("block")
        try:
            return super().visit_Block(node)
        finally:
            self._exit_scope(entered)

    def visit_VarDecl(self, node: VarDecl) -> SynthesizedAttributes:
        type_name = node.var_type.lexeme
        name = node.name.lexeme
        kind = "global" if (self._current_function is None and self._current_class is None) else "local"
        self._record_symbol(name, type_name, kind, line=getattr(node.name, "line", 0))

        result = SynthesizedAttributes()
        result.emit(f"declare {kind} {type_name} {name}")
        if node.array_size is not None:
            size = self.visit(node.array_size)
            result.extend(size)
            result.emit(f"{name}.size = {self._operand(node.array_size, size)}")
        if node.initializer is not None:
            initializer = self.visit(node.initializer)
            result.extend(initializer)
            result.emit(f"{name} = {self._operand(node.initializer, initializer)}")
        return result

    def visit_VariableExpr(self, node: VariableExpr) -> SynthesizedAttributes:
        attrs = SynthesizedAttributes(place=node.name)
        if self.scope_manager is not None and hasattr(self.scope_manager, "lookup"):
            sym = self.scope_manager.lookup(node.name)
            if sym is not None:
                attrs.type_name = getattr(sym, "data_type", None)
        return attrs

    # ---------- Function Definitions, Calls & Returns ----------

    def visit_FuncDecl(self, node: FuncDecl) -> SynthesizedAttributes:
        func_name = node.name.lexeme
        return_type = node.return_type.lexeme
        self._return_types[func_name] = self._normalize_type(return_type)

        prev_func = self._current_function
        self._current_function = func_name
        entered = self._enter_scope(f"function:{func_name}")
        try:
            result = SynthesizedAttributes()
            params_list = [p.name.lexeme for p in node.params]
            result.emit(f"func {func_name}:")
            result.emit(f"begin_function {func_name}({', '.join(params_list)})")

            for param in node.params:
                p_type = param.param_type.lexeme
                p_name = param.name.lexeme
                self._record_symbol(p_name, p_type, "parameter", line=getattr(param.name, "line", 0))
                result.emit(f"param_decl {p_type} {p_name}")

            # Visit body statements directly in the function scope
            if isinstance(node.body, Block):
                for stmt in node.body.statements:
                    result.extend(self.visit(stmt))
            else:
                result.extend(self.visit(node.body))

            result.emit(f"end_function {func_name}")
            result.type_name = self._normalize_type(return_type)
            return result
        finally:
            self._exit_scope(entered)
            self._current_function = prev_func

    def visit_CallExpr(self, node: CallExpr) -> SynthesizedAttributes:
        result = SynthesizedAttributes()
        callee_attrs = self.visit(node.callee)
        result.extend(callee_attrs)

        arg_places: List[str] = []
        for arg in node.arguments:
            arg_attrs = self.visit(arg)
            result.extend(arg_attrs)
            arg_places.append(self._operand(arg, arg_attrs))

        for arg_place in arg_places:
            result.emit(f"param {arg_place}")

        callee_name = self._operand(node.callee, callee_attrs)
        if isinstance(node.callee, MemberExpr):
            lookup_name = node.callee.member.lexeme
        else:
            lookup_name = callee_name

        temp = self.temps.new_temp()
        result.emit(f"{temp} = call {callee_name}, {len(arg_places)}")
        result.place = temp
        result.type_name = self._return_types.get(lookup_name)
        return result

    def visit_ReturnStmt(self, node: ReturnStmt) -> SynthesizedAttributes:
        if node.value is None:
            return SynthesizedAttributes(code=["return"])
        val_attrs = self.visit(node.value)
        result = SynthesizedAttributes()
        result.extend(val_attrs)
        result.emit(f"return {self._operand(node.value, val_attrs)}")
        result.type_name = val_attrs.type_name
        return result