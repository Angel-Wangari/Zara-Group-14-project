from dataclasses import dataclass
from typing import Optional

from src.parser.ast_nodes import Block, DoWhileStmt, FuncDecl, IfStmt, ReturnStmt
from src.semantic.errors import (
    FunctionValidationError,
    RedeclarationError,
    TypeMismatchError,
)


@dataclass(frozen=True)
class FunctionSignature:
    name: str
    parameter_types: tuple[str, ...]
    return_type: str
    line: int
    owner: Optional[str] = None


class FunctionValidator:
    """Collect function signatures and validate declarations, calls, and returns."""

    def __init__(self):
        self._functions: dict[tuple[Optional[str], str], FunctionSignature] = {}

    def register(
        self,
        declaration: FuncDecl,
        owner: Optional[str] = None,
    ) -> FunctionSignature:
        name = declaration.name.lexeme
        key = (owner, name)
        previous = self._functions.get(key)
        if previous is not None:
            raise RedeclarationError(
                name,
                declaration.name.line,
                declaration.name.column,
                previous.line,
            )

        seen_parameters = {}
        parameter_types = []
        for parameter in declaration.params:
            parameter_name = parameter.name.lexeme
            previous_line = seen_parameters.get(parameter_name)
            if previous_line is not None:
                raise RedeclarationError(
                    parameter_name,
                    parameter.name.line,
                    parameter.name.column,
                    previous_line,
                )
            seen_parameters[parameter_name] = parameter.name.line
            parameter_types.append(
                self._normalize_type(parameter.param_type.lexeme)
            )

        signature = FunctionSignature(
            name=name,
            parameter_types=tuple(parameter_types),
            return_type=self._normalize_type(declaration.return_type.lexeme),
            line=declaration.name.line,
            owner=owner,
        )
        self._functions[key] = signature
        return signature

    def lookup(
        self,
        name: str,
        owner: Optional[str] = None,
    ) -> Optional[FunctionSignature]:
        return self._functions.get((owner, name))

    def validate_call(
        self,
        signature: FunctionSignature,
        argument_types: list[str],
        line: int,
        column: Optional[int] = None,
    ) -> None:
        if len(argument_types) != len(signature.parameter_types):
            raise FunctionValidationError(
                f"Function '{signature.name}' expects "
                f"{len(signature.parameter_types)} argument(s), got {len(argument_types)}",
                line,
                column,
            )

        for index, (expected, actual) in enumerate(
            zip(signature.parameter_types, argument_types),
            start=1,
        ):
            if not self._is_compatible(expected, actual):
                raise TypeMismatchError(
                    expected,
                    actual,
                    line,
                    column,
                    context=f"argument {index} to '{signature.name}'",
                )

    def validate_definition(
        self,
        declaration: FuncDecl,
        signature: FunctionSignature,
    ) -> None:
        if signature.return_type != "void" and not self._block_returns(declaration.body):
            raise FunctionValidationError(
                f"Function '{signature.name}' does not return a value on every path",
                declaration.name.line,
                declaration.name.column,
            )

    def validate_return(
        self,
        signature: FunctionSignature,
        actual_type: Optional[str],
        line: int,
        column: Optional[int] = None,
    ) -> None:
        expected = signature.return_type
        if expected == "void":
            if actual_type is not None:
                raise FunctionValidationError(
                    f"Void function '{signature.name}' cannot return a value",
                    line,
                    column,
                )
            return

        if actual_type is None:
            raise FunctionValidationError(
                f"Function '{signature.name}' must return a value of type {expected}",
                line,
                column,
            )
        if not self._is_compatible(expected, actual_type):
            raise TypeMismatchError(
                expected,
                actual_type,
                line,
                column,
                context=f"return value from '{signature.name}'",
            )

    @staticmethod
    def _is_compatible(expected: str, actual: str) -> bool:
            return (
            expected == actual
            or (expected == "float" and actual == "integer")
            or "unknown" in (expected, actual)
        )

    @staticmethod
    def _normalize_type(type_name: str) -> str:
        if type_name in ("int", "integer"):
            return "integer"
        return type_name

    @classmethod
    def _block_returns(cls, block: Block) -> bool:
        for statement in block.statements:
            if isinstance(statement, ReturnStmt):
                return True
            if isinstance(statement, Block) and cls._block_returns(statement):
                return True
            if isinstance(statement, IfStmt):
                if (
                    statement.else_block is not None
                    and cls._block_returns(statement.then_block)
                    and cls._block_returns(statement.else_block)
                ):
                    return True
            if isinstance(statement, DoWhileStmt) and cls._block_returns(statement.body):
                return True
        return False
