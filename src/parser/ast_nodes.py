from dataclasses import dataclass, field
from typing import List, Optional, Union

from src.lexer.tokens import Token


class Node:
    """Base class for all AST nodes."""


# ---------- Program / Block ----------
@dataclass
class Program(Node):
    declarations: List[Node] = field(default_factory=list)


@dataclass
class Block(Node):
    statements: List[Node] = field(default_factory=list)


# ---------- Expressions (same shapes as expr_assign.py) ----------
@dataclass
class LiteralExpr(Node):
    value: Union[int, float, str]
    token: Token


@dataclass
class VariableExpr(Node):
    name: str
    token: Token


@dataclass
class IndexExpr(Node):
    target: Node
    index: Node
    token: Token


@dataclass
class UnaryExpr(Node):
    operator: Token
    operand: Node


@dataclass
class BinaryExpr(Node):
    left: Node
    operator: Token
    right: Node


@dataclass
class MemberExpr(Node):
    obj: Node
    member: Token


@dataclass
class CallExpr(Node):
    callee: Node                      # VariableExpr (function) or MemberExpr (method)
    arguments: List[Node]
    token: Token


@dataclass
class NewExpr(Node):
    class_name: Token
    arguments: List[Node]


# ---------- Statements ----------
@dataclass
class AssignStmt(Node):
    target: Node                      # VariableExpr | IndexExpr | MemberExpr
    value: Node
    token: Token


@dataclass
class ExprStmt(Node):
    expression: Node


@dataclass
class VarDecl(Node):
    var_type: Token                   # int / float / string / array / stack / class name
    name: Token
    initializer: Optional[Node] = None
    array_size: Optional[Node] = None


@dataclass
class IfStmt(Node):
    condition: Node
    then_block: Block
    else_block: Optional[Block] = None
    token: Optional[Token] = None


@dataclass
class ForStmt(Node):
    init: Optional[Node]              # VarDecl | AssignStmt | ExprStmt | None
    condition: Optional[Node]
    update: Optional[Node]            # AssignStmt | expression | None
    body: Block
    token: Optional[Token] = None


@dataclass
class DoWhileStmt(Node):
    body: Block
    condition: Node
    token: Optional[Token] = None


@dataclass
class ReturnStmt(Node):
    value: Optional[Node]
    token: Token


# ---------- Subprograms / Classes ----------
@dataclass
class Param(Node):
    param_type: Token
    name: Token


@dataclass
class FuncDecl(Node):
    return_type: Token
    name: Token
    params: List[Param]
    body: Block


@dataclass
class ClassDecl(Node):
    name: Token
    parent: Optional[Token]
    members: List[Node] = field(default_factory=list)   # VarDecl | FuncDecl

    # ---------- Week 9 OOP AST Nodes ----------
@dataclass
class ThisNode(Node):
    """Represents a reference to the current object instance (`this`)."""
    token: Token


@dataclass
class SuperNode(Node):
    """Represents a reference to the parent class instance (`super`)."""
    token: Token


@dataclass
class FieldAccessNode(Node):
    """Represents field access such as `obj.field`, `this.field`, or `super.field`."""
    obj: Node
    field_name: Token


@dataclass
class MethodCallNode(Node):
    """Represents a method call such as `obj.method(args)` or `this.method(args)`."""
    receiver: Node
    method_name: Token
    arguments: List[Node] = field(default_factory=list)
    token: Optional[Token] = None


@dataclass
class ObjectCreationNode(Node):
    """Represents object instantiation: `new ClassName(args)`."""
    class_name: Token
    arguments: List[Node] = field(default_factory=list)


@dataclass
class ClassNode(Node):
    """Represents a class declaration with optional parent, fields, and methods."""
    name: Token
    parent_class: Optional[Token] = None
    fields: List[VarDecl] = field(default_factory=list)
    methods: List[FuncDecl] = field(default_factory=list)
