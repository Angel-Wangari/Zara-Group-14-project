from typing import Optional

from src.lexer.tokens import Token
from src.parser.ast_nodes import AssignStmt, CallExpr, IndexExpr, MemberExpr, Node, VariableExpr
from src.semantic.errors import (
    InvalidMemberAccessError,
    TypeMismatchError,
    UndeclaredSymbolError,
)
from src.semantic.type_checker import ERROR_TYPE, SemanticAnalyzer
from src.symbol_table.symbol import Symbol


class ExtendedSemanticAnalyzer(SemanticAnalyzer):
    """Adds method-call resolution through inheritance, array element type
    consistency and stack rules on top of SemanticAnalyzer."""

    def _reset(self) -> None:
        super()._reset()
        # id(symbol) -> (symbol, element type); the symbol is kept so its id is never reused
        self._element_types: dict[int, tuple[Symbol, str]] = {}

    # ---------- Function and method calls ----------

    def _class_chain(self, class_name: Optional[str]) -> list[str]:
        chain: list[str] = []
        while class_name is not None and class_name in self._classes and class_name not in chain:
            chain.append(class_name)
            parent = self._classes[class_name].parent
            class_name = parent.lexeme if parent is not None else None
        return chain

    def _find_signature(self, name: str, owner: Optional[str]):
        for class_name in self._class_chain(owner):
            signature = self.function_validator.lookup(name, class_name)
            if signature is not None:
                return signature
        return None

    def _infer_call_type(self, node: CallExpr) -> str:
        if not isinstance(node.callee, (VariableExpr, MemberExpr)):
            return super()._infer_call_type(node)

        # Arguments first: mistakes inside them are reported even when the
        # call target is wrong.
        argument_types = [self._infer_type(argument) for argument in node.arguments]

        if isinstance(node.callee, VariableExpr):
            name = node.callee.name
            signature = self._find_signature(name, self._current_class)
            if signature is None:
                signature = self.function_validator.lookup(name, None)
            if signature is None:
                raise UndeclaredSymbolError(name, node.token.line, node.token.column)
        else:
            name = node.callee.member.lexeme
            owner = self._infer_type(node.callee.obj)
            if owner == ERROR_TYPE:
                return ERROR_TYPE
            if owner not in self.class_table.classes:
                raise TypeMismatchError(
                    "a class instance",
                    owner,
                    node.callee.member.line,
                    node.callee.member.column,
                    context=f"call to method '{name}'",
                )
            signature = self._find_signature(name, owner)
            if signature is None:
                raise InvalidMemberAccessError(
                    name, owner, node.callee.member.line, node.callee.member.column
                )

        self._guard(
            self.function_validator.validate_call,
            signature, argument_types, node.token.line, node.token.column,
        )
        return signature.return_type

    # ---------- Arrays and stacks ----------

    def _collection_symbol(self, node: Node) -> Optional[Symbol]:
        if isinstance(node, VariableExpr):
            return self.scope_manager.lookup(node.name)
        if isinstance(node, MemberExpr):
            owner = self._infer_type(node.obj)
            return self._class_fields.get(owner, {}).get(node.member.lexeme)
        return None

    def _element_type(self, symbol: Optional[Symbol]) -> Optional[str]:
        entry = self._element_types.get(id(symbol)) if symbol is not None else None
        return entry[1] if entry else None

    def visit_IndexExpr(self, node: IndexExpr) -> str:
        if self._infer_type(node.target) == "stack":
            raise TypeMismatchError(
                "array", "stack", node.token.line, node.token.column, context="indexing"
            )
        super().visit_IndexExpr(node)
        return self._element_type(self._collection_symbol(node.target)) or "unknown"

    def visit_AssignStmt(self, node: AssignStmt) -> None:
        if not isinstance(node.target, IndexExpr):
            return super().visit_AssignStmt(node)

        self._infer_type(node.target)
        actual = self._infer_type(node.value)
        symbol = self._collection_symbol(node.target.target)
        known = self._element_type(symbol)
        if known is None:
            # Zara arrays have no declared element type: the first element stored fixes it
            if symbol is not None and actual not in ("unknown", "void"):
                self._element_types[id(symbol)] = (symbol, actual)
            return
        self._require_compatible(
            known, actual, node.value, f"element of array '{symbol.name}'"
        )