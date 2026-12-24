from typing import List, Optional
from src.parser.error_recovery import PanicModeRecovery
from src.parser.parse_functions import parse_function

from src.lexer.tokens import Token, TokenType
from src.parser.ast_nodes import (
    AssignStmt,
    Block,
    CallExpr,
    ClassDecl,
    ClassNode,
    DoWhileStmt,
    ExprStmt,
    FieldAccessNode,
    ForStmt,
    FuncDecl,
    IndexExpr,
    IfStmt,
    LiteralExpr,
    MethodCallNode,
    MemberExpr,
    NewExpr,
    Node,
    ObjectCreationNode,
    Program,
    ReturnStmt,
    ThisNode,
    SuperNode,
    VarDecl,
    VariableExpr,
)
from src.parser.expr_assign import ExprAssignParser, ParseError

TYPE_TOKENS = (
    TokenType.INT,
    TokenType.INTEGER,
    TokenType.FLOAT,
    TokenType.STRING,
    TokenType.ARRAY,
    TokenType.STACK,
)


class Parser(ExprAssignParser):
    """Core recursive descent parser for Zara.

    Inherits self.tokens, self.pos, current(), match(), expect() and the
    expression levels (parse_expression ... parse_unary) from ExprAssignParser.
    """

    def __init__(self, tokens: List[Token]):
        super().__init__(tokens)
        self.errors: List[ParseError] = []
        self.recovery = PanicModeRecovery()

    # ---------- Token helpers ----------
    def is_at_end(self) -> bool:
        return self.current().type == TokenType.EOF

    def check(self, *types: TokenType) -> bool:
        return self.current().type in types

    def peek(self, offset: int = 1) -> Token:
        index = min(self.pos + offset, len(self.tokens) - 1)
        return self.tokens[index]

    def advance(self) -> Token:
        tok = self.current()
        if not self.is_at_end():
            self.pos += 1
        return tok

    # ---------- Entry point ----------
    def parse(self) -> Program:
        program = Program()
        while not self.is_at_end():
            try:
                program.declarations.append(self.parse_declaration())
            except ParseError as error:
                self.errors.append(error)
                self.synchronize()
        return program
    def synchronize(self) -> None:
        """Use panic-mode recovery to continue parsing after an error."""
        previous_position = self.pos

        self.pos = self.recovery.synchronize(
            self.tokens,
            self.pos
        )

        # Ensure the parser never gets stuck at the same token.
        if self.pos == previous_position and not self.is_at_end():
            self.pos = self.recovery.skip_invalid_token(
                self.tokens,
                self.pos
            )

    # ---------- Declarations ----------
    def parse_declaration(self) -> Node:
        if self.check(TokenType.CLASS):
            return self.parse_class()
        if self.check(TokenType.FUNC):
            return self.parse_function()
        if self.is_var_decl_start():
            return self.parse_var_decl()
        raise ParseError(
            f"Unexpected token {self.current().lexeme!r} at top level", self.current()
        )

    def is_var_decl_start(self) -> bool:
        if self.check(*TYPE_TOKENS):
            return True
        # Class-typed variable: ClassName varName
        return self.check(TokenType.IDENTIFIER) and self.peek().type == TokenType.IDENTIFIER

    def parse_type(self) -> Token:
        if self.check(*TYPE_TOKENS, TokenType.IDENTIFIER):
            return self.advance()
        raise ParseError("Expected a type name", self.current())

    def parse_var_decl(self, consume_semicolon: bool = True) -> VarDecl:
        var_type = self.parse_type()
        name = self.expect(TokenType.IDENTIFIER, "Expected variable name")

        array_size = None
        if var_type.type == TokenType.ARRAY and self.match(TokenType.LBRACKET):
            array_size = self.parse_expression()
            self.expect(TokenType.RBRACKET, "Expected ']' after array size")

        initializer = None
        if self.match(TokenType.ASSIGN):
            initializer = self.parse_expression()

        if consume_semicolon:
            self.expect(TokenType.SEMICOLON, "Expected ';' after variable declaration")
        return VarDecl(var_type, name, initializer, array_size)

    def parse_class(self) -> ClassDecl:
        self.expect(TokenType.CLASS, "Expected 'class'")
        name = self.expect(TokenType.IDENTIFIER, "Expected class name")
        parent = self.parseInheritanceClause()
        self.expect(TokenType.LBRACE, "Expected '{' before class body")

        members: List[Node] = []
        while not self.check(TokenType.RBRACE) and not self.is_at_end():
            if self.check(TokenType.FUNC):
                members.append(self.parse_function())
            elif self.is_var_decl_start():
                members.append(self.parse_var_decl())
            else:
                raise ParseError("Expected field or method in class body", self.current())

        self.expect(TokenType.RBRACE, "Expected '}' after class body")
        return ClassDecl(name, parent, members)

    def parseClassDeclaration(self) -> ClassNode:
        """Parse a class into the dedicated OOP AST representation."""
        self.expect(TokenType.CLASS, "Expected 'class'")
        name = self.expect(TokenType.IDENTIFIER, "Expected class name")
        parent = self.parseInheritanceClause()
        self.expect(TokenType.LBRACE, "Expected '{' before class body")

        fields: List[VarDecl] = []
        methods: List[FuncDecl] = []
        while not self.check(TokenType.RBRACE) and not self.is_at_end():
            if self.check(TokenType.FUNC):
                methods.append(self.parse_function())
            elif self.is_var_decl_start():
                fields.append(self.parse_var_decl())
            else:
                raise ParseError("Expected field or method in class body", self.current())

        self.expect(TokenType.RBRACE, "Expected '}' after class body")
        return ClassNode(name, parent, fields, methods)

    def parseInheritanceClause(self) -> Optional[Token]:
        """Parse an optional `extends ClassName` clause."""
        if not self.match(TokenType.EXTENDS):
            return None
        return self.expect(TokenType.IDENTIFIER, "Expected parent class name")

    def parse_function(self) -> Node:
        return parse_function(self)

    def parse_if_statement(self) -> Node:
        token = self.expect(TokenType.IF, "Expected 'if'")
        self.expect(TokenType.LPAREN, "Expected '(' after 'if'")
        condition = self.parse_expression()
        self.expect(TokenType.RPAREN, "Expected ')' after if condition")
        then_block = self.parse_block()

        else_block = None
        if self.match(TokenType.ELSE):
            else_block = self.parse_block()

        return IfStmt(
            condition=condition,
            then_block=then_block,
            else_block=else_block,
            token=token,
        )

    def parse_for_loop(self) -> Node:
        token = self.expect(TokenType.FOR, "Expected 'for'")
        self.expect(TokenType.LPAREN, "Expected '(' after 'for'")

        init = None
        if not self.check(TokenType.SEMICOLON):
            if self.is_var_decl_start():
                init = self.parse_var_decl(consume_semicolon=False)
            else:
                init = self.parse_assign_or_expr(consume_semicolon=False)
        self.expect(TokenType.SEMICOLON, "Expected ';' after for-loop initialization")

        condition = None
        if not self.check(TokenType.SEMICOLON):
            condition = self.parse_expression()
        self.expect(TokenType.SEMICOLON, "Expected ';' after for-loop condition")

        update = None
        if not self.check(TokenType.RPAREN):
            update = self.parse_assign_or_expr(consume_semicolon=False)
        self.expect(TokenType.RPAREN, "Expected ')' after for-loop update")

        body = self.parse_block()
        return ForStmt(
            init=init,
            condition=condition,
            update=update,
            body=body,
            token=token,
        )

    def parse_do_while_loop(self) -> Node:
        token = self.expect(TokenType.DO, "Expected 'do'")
        body = self.parse_block()
        self.expect(TokenType.WHILE, "Expected 'while' after do block")
        self.expect(TokenType.LPAREN, "Expected '(' after 'while'")
        condition = self.parse_expression()
        self.expect(TokenType.RPAREN, "Expected ')' after do-while condition")
        self.expect(TokenType.SEMICOLON, "Expected ';' after do-while statement")

        return DoWhileStmt(
            body=body,
            condition=condition,
            token=token,
        )

    # ---------- Statements ----------
    def parse_block(self) -> Block:
        self.expect(TokenType.LBRACE, "Expected '{'")
        statements: List[Node] = []

        while not self.check(TokenType.RBRACE) and not self.is_at_end():
            previous_position = self.pos

            try:
                statements.append(self.parse_statement())

            except ParseError as error:
                self.errors.append(error)

                self.pos = self.recovery.recover_statement(
                    self.tokens,
                    self.pos
                )

                # Guarantee progress if recovery cannot move forward.
                if self.pos == previous_position and not self.check(
                    TokenType.RBRACE
                ) and not self.is_at_end():
                    self.advance()

        self.expect(TokenType.RBRACE, "Expected '}'")
        return Block(statements)

    def parse_statement(self) -> Node:
        if self.is_var_decl_start():
            return self.parse_var_decl()
        if self.check(TokenType.IF):
            return self.parse_if_statement()
        if self.check(TokenType.FOR):
            return self.parse_for_loop()
        if self.check(TokenType.DO):
            return self.parse_do_while_loop()
        if self.check(TokenType.RETURN):
            return self.parse_return()
        if self.check(TokenType.LBRACE):
            return self.parse_block()
        return self.parse_assign_or_expr(consume_semicolon=True)

    def parse_return(self) -> ReturnStmt:
        tok = self.expect(TokenType.RETURN, "Expected 'return'")
        value = None
        if not self.check(TokenType.SEMICOLON):
            value = self.parse_expression()
        self.expect(TokenType.SEMICOLON, "Expected ';' after return")
        return ReturnStmt(value, tok)

    def parse_assign_or_expr(self, consume_semicolon: bool = True) -> Node:
        """Parses `target = expr` or a plain expression statement.
        Use consume_semicolon=False inside for-loop headers."""
        expr = self.parse_expression()
        if self.check(TokenType.ASSIGN):
            assign_tok = self.advance()
            if not isinstance(expr, (VariableExpr, IndexExpr, MemberExpr)):
                raise ParseError("Invalid assignment target", assign_tok)
            value = self.parse_expression()
            node: Node = AssignStmt(target=expr, value=value, token=assign_tok)
        else:
            node = ExprStmt(expr)
        if consume_semicolon:
            self.expect(TokenType.SEMICOLON, "Expected ';' after statement")
        return node

    # ---------- Expression overrides (calls, members, new) ----------
    def parse_primary(self) -> Node:
        expr = self.parse_atom()
        while True:
            if self.check(TokenType.LBRACKET):
                tok = self.advance()
                index = self.parse_expression()
                self.expect(TokenType.RBRACKET, "Expected ']' after index expression")
                expr = IndexExpr(target=expr, index=index, token=tok)
            elif self.check(TokenType.DOT) and self.peek().type == TokenType.IDENTIFIER:
                if self.peek(2).type == TokenType.LPAREN:
                    method_call = self.parseMethodCall(expr)
                    expr = CallExpr(
                        callee=MemberExpr(
                            obj=method_call.receiver,
                            member=method_call.method_name,
                        ),
                        arguments=method_call.arguments,
                        token=method_call.token,
                    )
                else:
                    field_access = self.parseFieldAccess(expr)
                    expr = MemberExpr(
                        obj=field_access.obj,
                        member=field_access.field_name,
                    )
            elif self.check(TokenType.LPAREN):
                tok = self.advance()
                args = self.parse_arguments()
                self.expect(TokenType.RPAREN, "Expected ')' after arguments")
                expr = CallExpr(callee=expr, arguments=args, token=tok)
            else:
                return expr

    def parseObjectCreation(self) -> ObjectCreationNode:
        """Parse `new ClassName(arguments)`."""
        self.expect(TokenType.NEW, "Expected 'new'")
        class_name = self.expect(TokenType.IDENTIFIER, "Expected class name after 'new'")
        self.expect(TokenType.LPAREN, "Expected '(' after class name")
        args = self.parse_arguments()
        self.expect(TokenType.RPAREN, "Expected ')' after arguments")
        return ObjectCreationNode(class_name=class_name, arguments=args)

    def parseMethodCall(self, receiver: Node) -> MethodCallNode:
        """Parse a method call suffix on an already-parsed receiver."""
        self.expect(TokenType.DOT, "Expected '.' before method name")
        method_name = self.expect(TokenType.IDENTIFIER, "Expected method name after '.'")
        token = self.expect(TokenType.LPAREN, "Expected '(' after method name")
        args = self.parse_arguments()
        self.expect(TokenType.RPAREN, "Expected ')' after arguments")
        return MethodCallNode(receiver, method_name, args, token)

    def parseFieldAccess(self, receiver: Node) -> FieldAccessNode:
        """Parse a field access suffix on an already-parsed receiver."""
        self.expect(TokenType.DOT, "Expected '.' before field name")
        field_name = self.expect(TokenType.IDENTIFIER, "Expected field name after '.'")
        return FieldAccessNode(receiver, field_name)

    def parse_atom(self) -> Node:
        tok = self.current()

        if tok.type == TokenType.INT_LIT:
            self.advance()
            return LiteralExpr(value=int(tok.lexeme), token=tok)
        if tok.type == TokenType.FLOAT_LIT:
            self.advance()
            return LiteralExpr(value=float(tok.lexeme), token=tok)
        if tok.type == TokenType.STRING_LIT:
            self.advance()
            return LiteralExpr(value=tok.lexeme[1:-1], token=tok)
        if tok.type == TokenType.IDENTIFIER:
            self.advance()
            return VariableExpr(name=tok.lexeme, token=tok)
        if tok.type == TokenType.NEW:
            creation = self.parseObjectCreation()
            return NewExpr(class_name=creation.class_name, arguments=creation.arguments)
        if tok.type == TokenType.THIS:
            self.advance()
            return ThisNode(tok)
        if tok.type == TokenType.SUPER:
            self.advance()
            return SuperNode(tok)
        if tok.type == TokenType.LPAREN:
            self.advance()
            inner = self.parse_expression()
            self.expect(TokenType.RPAREN, "Expected ')' after expression")
            return inner

        raise ParseError(
            f"Unexpected token {tok.type.name} ({tok.lexeme!r}) in expression", tok
        )

    def parse_arguments(self) -> List[Node]:
        args: List[Node] = []
        if self.check(TokenType.RPAREN):
            return args
        args.append(self.parse_expression())
        while self.match(TokenType.COMMA):
            args.append(self.parse_expression())
        return args