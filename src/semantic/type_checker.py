from dataclasses import fields
from typing import Any, Optional
from src.oop.class_table import ClassTable

from src.lexer.tokens import Token, TokenType
from src.parser.ast_nodes import (
    AssignStmt,
    BinaryExpr,
    Block,
    CallExpr,
    ClassDecl,
    DoWhileStmt,
    ExprStmt,
    ForStmt,
    FuncDecl,
    IfStmt,
    IndexExpr,
    LiteralExpr,
    MemberExpr,
    NewExpr,
    Node,
    Program,
    ReturnStmt,
    UnaryExpr,
    VarDecl,
    VariableExpr,
)
from src.semantic.errors import (
    FunctionValidationError,
    InvalidMemberAccessError,
    RedeclarationError,
    SemanticError,
    TypeMismatchError,
    UndeclaredSymbolError,
)
from src.semantic.function_validator import FunctionSignature, FunctionValidator
from src.semantic.scope_manager import ScopeManager
from src.symbol_table.symbol import DataType, Kind, Symbol


_DATA_TYPES = {
    "int": DataType.INTEGER,
    "integer": DataType.INTEGER,
    "float": DataType.FLOAT,
    "string": DataType.STRING,
    "array": DataType.ARRAY,
    "stack": DataType.STACK,
}


# Type given to an expression that already produced an error. It is
# compatible with every other type, so one root mistake is reported once and
# never causes follow-up type errors.
ERROR_TYPE = "unknown"

_EXPRESSION_NODES = (
    LiteralExpr, VariableExpr, IndexExpr, UnaryExpr,
    BinaryExpr, MemberExpr, CallExpr, NewExpr,
)


class SemanticAnalyzer:
    """Runs declaration, function-validation, and type-checking passes.

    Errors do not stop the analysis: each one is recorded in `self.errors`
    (and sent to the reporter), the offending node gets ERROR_TYPE, and the
    traversal continues.  analyze() raises the first recorded error at the
    end unless raise_on_error=False.
    """

    def __init__(self, reporter=None):
        self.reporter = reporter
        self._reset()

    def analyze(self, node: Node, raise_on_error: bool = True) -> None:
        """Run semantic passes on a parser-produced program.

        Every error is collected in `self.errors` (and sent to the
        reporter).  When raise_on_error is true (the default) the first one
        is raised after the whole tree has been analyzed.
        """
        if not isinstance(node, Node):
            raise TypeError("analyze() expects an AST Node")

        self._reset()
        try:
            if isinstance(node, Program):
                self._prepare_program(node)
            self.visit(node)
        except SemanticError as error:
            self._record_error(error)

        if self.errors and raise_on_error:
            raise self.errors[0]

    def _record_error(self, error: SemanticError) -> bool:
        """Store an error once; identical repeats are dropped."""
        errors = self.__dict__.setdefault("errors", [])
        seen = self.__dict__.setdefault("_seen_errors", set())
        key = (type(error).__name__, error.message, error.line, error.column)
        if key in seen:
            return False
        seen.add(key)
        errors.append(error)
        reporter = getattr(self, "reporter", None)
        if reporter is not None:
            reporter.semantic_error(error)
        return True

    def _guard(self, action, *args):
        """Run a check; record (instead of propagating) a semantic error."""
        try:
            return action(*args)
        except SemanticError as error:
            self._record_error(error)
            return None

    def visit(self, node: Node) -> Any:
        if not isinstance(node, Node):
            raise TypeError("visit() expects an AST Node")
        visitor = getattr(self, f"visit_{type(node).__name__}", self.generic_visit)
        try:
            return visitor(node)
        except SemanticError as error:
            self._record_error(error)
            return ERROR_TYPE if isinstance(node, _EXPRESSION_NODES) else None

    def generic_visit(self, node: Node) -> None:
        for field in fields(node):
            self._visit_child(getattr(node, field.name))

    def _visit_child(self, value: Any) -> None:
        if isinstance(value, Node):
            self.visit(value)
        elif isinstance(value, (list, tuple)):
            for item in value:
                self._visit_child(item)

    def _reset(self) -> None:
        self.scope_manager = ScopeManager()
        self.function_validator = FunctionValidator()
        self._classes: dict[str, ClassDecl] = {}
        self._class_fields: dict[str, dict[str, Symbol]] = {}
        self._current_function = None
        self._current_class = None
        self.class_table = ClassTable()
        self.errors: list[SemanticError] = []
        self._seen_errors: set = set()
        self._reported_undeclared: set = set()

    def _prepare_program(self, program: Program) -> None:
        top_level_names = {}
        duplicates = set()

        for declaration in program.declarations:
            name_token = self._declaration_name(declaration)
            if name_token is None:
                continue

            if name_token.lexeme in top_level_names:
                self._record_error(RedeclarationError(
                    name_token.lexeme,
                    name_token.line,
                    name_token.column,
                    top_level_names[name_token.lexeme].line,
                ))
                duplicates.add(id(declaration))
                continue

            top_level_names[name_token.lexeme] = name_token

            if isinstance(declaration, ClassDecl):
                self._classes[name_token.lexeme] = declaration

        for declaration in self._classes.values():
            self.class_table.register(declaration)

        class_errors: list = []
        self.class_table.validate(class_errors)
        for error in class_errors:
            self._record_error(error)

        for class_name, declaration in self._classes.items():
            self._prepare_class(class_name, declaration)

        for declaration in program.declarations:
            if id(declaration) in duplicates:
                continue
            if isinstance(declaration, VarDecl):
                symbol = self._safe_symbol(
                    declaration.var_type,
                    declaration.name,
                    Kind.VARIABLE,
                    declaration.array_size,
                )
                self._guard(self.scope_manager.define, symbol)
            elif isinstance(declaration, FuncDecl):
                self._guard(self._validate_function_types, declaration)
                self._guard(self.function_validator.register, declaration)

    def _prepare_class(self, class_name: str, declaration: ClassDecl) -> None:
        fields: dict[str, Symbol] = {}
        member_names: dict[str, Token] = {}
        methods = []
        for member in declaration.members:
            name_token = self._declaration_name(member)
            if name_token is None:
                continue
            previous = member_names.get(name_token.lexeme)
            if previous is not None:
                self._record_error(RedeclarationError(
                    name_token.lexeme,
                    name_token.line,
                    name_token.column,
                    previous.line,
                ))
                continue
            member_names[name_token.lexeme] = name_token
            if isinstance(member, VarDecl):
                fields[name_token.lexeme] = self._safe_symbol(
                    member.var_type,
                    member.name,
                    Kind.VARIABLE,
                    member.array_size,
                )
            elif isinstance(member, FuncDecl):
                self._guard(self._validate_function_types, member)
                methods.append(member)

        self._class_fields[class_name] = fields
        for method in methods:
            self._guard(self.function_validator.register, method, class_name)

    def _safe_symbol(
        self,
        type_token: Token,
        name_token: Token,
        kind: Kind,
        array_size: Optional[Node] = None,
    ) -> Symbol:
        """Build a symbol; on a type error record it and use ERROR_TYPE so
        later uses of the name do not report extra errors."""
        try:
            return self._make_symbol(type_token, name_token, kind, array_size)
        except SemanticError as error:
            self._record_error(error)
            return Symbol(
                name=name_token.lexeme,
                kind=kind,
                data_type=None,
                line=name_token.line,
                type_name=ERROR_TYPE,
            )

    @staticmethod
    def _declaration_name(node: Node) -> Optional[Token]:
        if isinstance(node, (VarDecl, FuncDecl, ClassDecl)):
            return node.name
        return None

    def _validate_function_types(self, declaration: FuncDecl) -> None:
        self._type_name(declaration.return_type, allow_void=True)
        for parameter in declaration.params:
            self._type_name(parameter.param_type)

    def _type_name(self, token: Token, allow_void: bool = False) -> str:
        if token.type == TokenType.VOID:
            if allow_void:
                return "void"
            raise TypeMismatchError(
                "a value type",
                "void",
                token.line,
                token.column,
                context="declaration",
            )
        name = _normalize_type(token.lexeme)
        if name not in _DATA_TYPES and name not in self._classes:
            raise UndeclaredSymbolError(name, token.line, token.column)
        return name

    def _make_symbol(
        self,
        type_token: Token,
        name_token: Token,
        kind: Kind,
        array_size: Optional[Node] = None,
    ) -> Symbol:
        type_name = self._type_name(type_token)
        size = None
        size_value = _constant_integer(array_size)
        if type_name == "array" and isinstance(array_size, LiteralExpr):
            if size_value is None:
                raise TypeMismatchError(
                    "integer array size",
                    _literal_type(array_size.value),
                    array_size.token.line,
                    array_size.token.column,
                    context="array declaration",
                )
        if type_name == "array" and size_value is not None:
            if size_value <= 0:
                raise TypeMismatchError(
                    "positive array size",
                    str(size_value),
                    _node_token(array_size).line,
                    _node_token(array_size).column,
                    context="array declaration",
                )
            size = size_value
        data_type = _DATA_TYPES.get(type_name)
        if type_name in ("array", "stack"):
            data_type = None
        return Symbol(
            name=name_token.lexeme,
            kind=kind,
            data_type=data_type,
            size=size,
            line=name_token.line,
            type_name=None if data_type is not None else type_name,
        )

    def visit_Program(self, node: Program) -> None:
        for declaration in node.declarations:
            if isinstance(declaration, VarDecl):
                self._guard(self._check_initializer, declaration)
            else:
                self.visit(declaration)

    def visit_ClassDecl(self, node: ClassDecl) -> None:
        class_name = node.name.lexeme
        previous_class = self._current_class
        self._current_class = class_name
        self.scope_manager.enter_scope(f"class:{class_name}")
        try:
            for member in node.members:
                if isinstance(member, VarDecl):
                    symbol = self._class_fields.get(class_name, {}).get(member.name.lexeme)
                    if symbol is not None:
                        self._guard(self._define_symbol, symbol, member.name)
            for member in node.members:
                if isinstance(member, VarDecl):
                    self._guard(self._check_initializer, member)
                else:
                    self.visit(member)
        finally:
            self.scope_manager.exit_scope()
            self._current_class = previous_class

    def visit_FuncDecl(self, node: FuncDecl) -> None:
        owner = self._current_class
        signature = self.function_validator.lookup(node.name.lexeme, owner)
        if signature is None:
            # Registration failed earlier (the error is already recorded):
            # build a signature so the body is still checked.
            signature = FunctionSignature(
                name=node.name.lexeme,
                parameter_types=tuple(
                    _normalize_type(p.param_type.lexeme) for p in node.params
                ),
                return_type=_normalize_type(node.return_type.lexeme),
                line=node.name.line,
                owner=owner,
            )
        previous_function = self._current_function
        self._current_function = signature
        self.scope_manager.enter_scope(f"function:{node.name.lexeme}")
        try:
            for parameter in node.params:
                symbol = self._safe_symbol(
                    parameter.param_type,
                    parameter.name,
                    Kind.PARAMETER,
                )
                self._guard(self._define_symbol, symbol, parameter.name)
            self._visit_block(node.body, create_scope=False)
            self._guard(self.function_validator.validate_definition, node, signature)
        finally:
            self.scope_manager.exit_scope()
            self._current_function = previous_function

    def visit_Block(self, node: Block) -> None:
        self._visit_block(node, create_scope=True)

    def _visit_block(self, node: Block, create_scope: bool) -> None:
        if create_scope:
            self.scope_manager.enter_scope("block")
        try:
            for statement in node.statements:
                self.visit(statement)
        finally:
            if create_scope:
                self.scope_manager.exit_scope()

    def visit_VarDecl(self, node: VarDecl) -> None:
        symbol = self._safe_symbol(
            node.var_type, node.name, Kind.VARIABLE, node.array_size
        )
        try:
            self._define_symbol(symbol, node.name)
        except SemanticError as error:
            # Duplicate name: report it, but still check the initializer
            # expression for its own mistakes.
            self._record_error(error)
            if node.initializer is not None:
                self._infer_type(node.initializer)
            return
        self._check_initializer(node)

    def _check_initializer(self, node: VarDecl) -> None:
        symbol = self.scope_manager.lookup(node.name.lexeme)
        if symbol is None:
            symbol = self._class_fields.get(self._current_class or "", {}).get(
                node.name.lexeme
            )
        if symbol is None:
            raise UndeclaredSymbolError(
                node.name.lexeme,
                node.name.line,
                node.name.column,
            )

        if node.array_size is not None:
            size_type = self._infer_type(node.array_size)
            self._require_compatible(
                "integer",
                size_type,
                node.array_size,
                "array size",
            )
        if node.initializer is not None:
            actual_type = self._infer_type(node.initializer)
            self._require_compatible(
                _symbol_type(symbol),
                actual_type,
                node.initializer,
                f"initializer for '{node.name.lexeme}'",
            )

    def _define_symbol(self, symbol: Symbol, name_token: Optional[Token] = None) -> None:
        current_scope = self.scope_manager.current_scope()
        previous = current_scope.lookup_local(symbol.name)
        if previous is not None:
            raise RedeclarationError(
                symbol.name,
                name_token.line if name_token is not None else (symbol.line or 1),
                name_token.column if name_token is not None else None,
                previous_line=previous.line,
            )
        self.scope_manager.define(symbol)

    def visit_AssignStmt(self, node: AssignStmt) -> None:
        # Only expressions that refer to writable storage can be assignment targets.
        if not isinstance(node.target, (VariableExpr, IndexExpr, MemberExpr)):
            token = _node_token(node.target)
            raise TypeMismatchError(
                "assignable target (variable, array index, or member)",
                type(node.target).__name__,
                token.line,
                token.column,
                context="assignment target",
            )

        expected = self._infer_type(node.target)
        actual = self._infer_type(node.value)
        self._require_compatible(expected, actual, node.value, "assignment")

    def visit_ExprStmt(self, node: ExprStmt) -> None:
        self._infer_type(node.expression)

    def visit_IfStmt(self, node: IfStmt) -> None:
        self._require_condition(node.condition)
        self.visit(node.then_block)
        if node.else_block is not None:
            self.visit(node.else_block)

    def visit_ForStmt(self, node: ForStmt) -> None:
        self.scope_manager.enter_scope("for")
        try:
            if node.init is not None:
                self.visit(node.init)
            if node.condition is not None:
                self._require_condition(node.condition)
            if node.update is not None:
                self.visit(node.update)
            self.visit(node.body)
        finally:
            self.scope_manager.exit_scope()

    def visit_DoWhileStmt(self, node: DoWhileStmt) -> None:
        self.visit(node.body)
        self._require_condition(node.condition)

    def visit_ReturnStmt(self, node: ReturnStmt) -> None:
        if self._current_function is None:
            raise FunctionValidationError(
                "Return statement is not inside a function",
                node.token.line,
                node.token.column,
            )
        actual_type = self._infer_type(node.value) if node.value is not None else None
        self.function_validator.validate_return(
            self._current_function,
            actual_type,
            node.token.line,
            node.token.column,
        )

    def _require_condition(self, expression: Node) -> None:
        actual = self._infer_type(expression)
        self._guard(
            self._require_compatible, "boolean", actual, expression, "condition"
        )

    def _infer_type(self, node: Optional[Node]) -> str:
        if node is None:
            return "void"
        return self.visit(node)

    def visit_LiteralExpr(self, node: LiteralExpr) -> str:
        return _literal_type(node.value)

    def visit_VariableExpr(self, node: VariableExpr) -> str:
        symbol = self.scope_manager.lookup(node.name)
        if symbol is None:
            scope_key = (
                self._current_function.name if self._current_function else None,
                self._current_class,
                node.name,
            )
            if scope_key not in self._reported_undeclared:
                self._reported_undeclared.add(scope_key)
                raise UndeclaredSymbolError(node.name, node.token.line, node.token.column)
            return ERROR_TYPE
        return _symbol_type(symbol)

    def visit_UnaryExpr(self, node: UnaryExpr) -> str:
        operand_type = self._infer_type(node.operand)
        if operand_type not in ("integer", "float", "unknown"):
            raise TypeMismatchError(
                "integer or float",
                operand_type,
                node.operator.line,
                node.operator.column,
                context="unary minus",
            )
        # Preserve uncertainty when the indexed element's type is not known.
        return operand_type

    def visit_BinaryExpr(self, node: BinaryExpr) -> str:
        return self._infer_binary_type(node)

    def visit_IndexExpr(self, node: IndexExpr) -> str:
        target_type = self._infer_type(node.target)
        if target_type not in ("array", "stack", "unknown"):
            raise TypeMismatchError(
                "array or stack",
                target_type,
                node.token.line,
                node.token.column,
                context="indexing",
            )
        index_type = self._infer_type(node.index)
        self._require_compatible("integer", index_type, node.index, "index")
        return "unknown"

    def visit_MemberExpr(self, node: MemberExpr) -> str:
        owner = self._infer_type(node.obj)
        if owner == ERROR_TYPE:
            return ERROR_TYPE
        if owner not in self.class_table.classes:
            raise TypeMismatchError(
                "a class instance",
                owner,
                node.member.line,
                node.member.column,
                context=f"access to member '{node.member.lexeme}'",
            )
        member = self.class_table.lookup_field(
            owner, node.member.lexeme
        )

        if member is None:
            raise InvalidMemberAccessError(
                node.member.lexeme,
                owner,
                node.member.line,
                node.member.column,
            )

        return _symbol_type(
            self._make_symbol(
                member.var_type,
                member.name,
                Kind.VARIABLE,
                member.array_size,
            )
        )

    def visit_CallExpr(self, node: CallExpr) -> str:
        return self._infer_call_type(node)

    def visit_NewExpr(self, node: NewExpr) -> str:
        class_name = node.class_name.lexeme

        arguments = [
            self._infer_type(argument) for argument in node.arguments
        ]

        if class_name not in self._classes:
            raise UndeclaredSymbolError(
                class_name,
                node.class_name.line,
                node.class_name.column,
            )

        constructor = self.class_table.lookup_method(
            class_name, class_name
        )

        if constructor is None:
            if arguments:
                self._guard(self._raise_no_constructor, node, class_name)
        else:
            signature = self.function_validator.lookup(
                class_name, constructor[0]
            )
            if signature is not None:
                self._guard(
                    self.function_validator.validate_call,
                    signature,
                    arguments,
                    node.class_name.line,
                    node.class_name.column,
                )

        return class_name

    @staticmethod
    def _raise_no_constructor(node: NewExpr, class_name: str) -> None:
        raise FunctionValidationError(
            f"Class '{class_name}' has no constructor accepting arguments",
            node.class_name.line,
            node.class_name.column,
        )

    def _infer_binary_type(self, node: BinaryExpr) -> str:
        left_type = self._infer_type(node.left)
        right_type = self._infer_type(node.right)
        operator_type = node.operator.type

        if operator_type == TokenType.EQUAL_EQUAL:
            if not _are_comparable(left_type, right_type):
                raise TypeMismatchError(
                    left_type,
                    right_type,
                    node.operator.line,
                    node.operator.column,
                    context="equality comparison",
                )
            return "boolean"

        if operator_type == TokenType.GREATER:
            if not _is_numeric_or_unknown(left_type) or not _is_numeric_or_unknown(
                right_type
            ):
                raise TypeMismatchError(
                    "numeric operands",
                    f"{left_type} and {right_type}",
                    node.operator.line,
                    node.operator.column,
                    context="comparison",
                )
            return "boolean"

        if not _is_numeric_or_unknown(left_type) or not _is_numeric_or_unknown(
            right_type
        ):
            raise TypeMismatchError(
                "numeric operands",
                f"{left_type} and {right_type}",
                node.operator.line,
                node.operator.column,
                context="arithmetic",
            )

        # If either operand is unknown (for example, an array element whose
        # element type is not tracked), the result cannot be inferred safely.
        if "unknown" in (left_type, right_type):
            return "unknown"
        if operator_type == TokenType.SLASH or "float" in (left_type, right_type):
            return "float"
        return "integer"

    def _infer_call_type(self, node: CallExpr) -> str:
        owner = None

        # Arguments are checked first so mistakes inside them are reported
        # even when the call target itself is wrong.
        arguments = [
            self._infer_type(argument) for argument in node.arguments
        ]

        if isinstance(node.callee, VariableExpr):
            name = node.callee.name
            signature = self.function_validator.lookup(name)

        elif isinstance(node.callee, MemberExpr):
            owner = self._infer_type(node.callee.obj)
            name = node.callee.member.lexeme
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
            method = self.class_table.lookup_method(owner, name)

            signature = (
                self.function_validator.lookup(name, method[0])
                if method else None
            )
            if signature is None:
                raise InvalidMemberAccessError(
                    name, owner, node.callee.member.line, node.callee.member.column
                )

        else:
            raise FunctionValidationError(
                "Call target is not a function or method",
                node.token.line,
                node.token.column,
            )

        if signature is None:
            raise UndeclaredSymbolError(
                name, node.token.line, node.token.column
            )

        # The call itself is valid enough to know its result type, so a bad
        # argument does not turn the result into an error type.
        self._guard(
            self.function_validator.validate_call,
            signature,
            arguments,
            node.token.line,
            node.token.column,
        )

        return signature.return_type

    def _require_compatible(
        self,
        expected: str,
        actual: str,
        node: Node,
        context: str,
    ) -> None:
        if not _is_compatible(expected, actual):
            token = _node_token(node)
            raise TypeMismatchError(
                expected,
                actual,
                token.line,
                token.column,
                context=context,
            )


def _normalize_type(type_name: str) -> str:
    if type_name in ("int", "integer"):
        return "integer"
    return type_name


def _literal_type(value: Any) -> str:
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "float"
    if isinstance(value, str):
        return "string"
    raise TypeError(f"Unsupported literal value: {type(value).__name__}")


def _constant_integer(node: Optional[Node]) -> Optional[int]:
    if isinstance(node, LiteralExpr) and isinstance(node.value, int) and not isinstance(node.value, bool):
        return node.value
    if (
        isinstance(node, UnaryExpr)
        and node.operator.type == TokenType.MINUS
        and isinstance(node.operand, LiteralExpr)
        and isinstance(node.operand.value, int)
        and not isinstance(node.operand.value, bool)
    ):
        return -node.operand.value
    return None


def _is_numeric_or_unknown(type_name: str) -> bool:
    return type_name in ("integer", "float", "unknown")


def _are_comparable(left: str, right: str) -> bool:
    """Return whether equality comparison is valid in either operand order."""
    if "unknown" in (left, right):
        return True
    if left in ("integer", "float") and right in ("integer", "float"):
        return True
    return left == right


def _is_compatible(expected: str, actual: str) -> bool:
    return (
        expected == actual
        or (expected == "float" and actual == "integer")
        or expected == "unknown"
        or actual == "unknown"
    )


def _symbol_type(symbol: Symbol) -> str:
    if symbol.data_type is not None:
        return symbol.data_type.value
    return symbol.type_name or "unknown"


def _node_token(node: Node) -> Token:
    if isinstance(node, (LiteralExpr, VariableExpr, IndexExpr, CallExpr)):
        return node.token
    if isinstance(node, UnaryExpr):
        return node.operator
    if isinstance(node, BinaryExpr):
        return node.operator
    if isinstance(node, MemberExpr):
        return node.member
    if isinstance(node, NewExpr):
        return node.class_name
    if isinstance(node, ReturnStmt):
        return node.token
    raise TypeError(f"AST node has no source token: {type(node).__name__}")