import unittest

from src.lexer.lexer import Lexer
from src.parser.ast_nodes import (
    AssignStmt,
    BinaryExpr,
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
    MethodCallNode,
    MemberExpr,
    NewExpr,
    ObjectCreationNode,
    Program,
    ReturnStmt,
    VarDecl,
)
from src.parser.expr_assign import ParseError
from src.parser.recursive_descent import Parser
from src.parser.ast_printer import format_ast


def make_parser(code: str) -> Parser:
    return Parser(Lexer(code).tokenize())


def parse_program(code: str):
    parser = make_parser(code)
    return parser.parse(), parser


def parse_block(code: str) -> Block:
    return make_parser(code).parse_block()


class TestDeclarations(unittest.TestCase):
    def test_primitive_declarations(self):
        program, parser = parse_program('int x = 5; float f = 1.5; string s = "hi";')
        self.assertEqual(parser.errors, [])
        self.assertIsInstance(program, Program)
        self.assertEqual(len(program.declarations), 3)
        self.assertTrue(all(isinstance(d, VarDecl) for d in program.declarations))
        self.assertEqual(program.declarations[0].name.lexeme, "x")
        self.assertEqual(program.declarations[0].initializer.value, 5)

    def test_declaration_without_initializer(self):
        program, parser = parse_program("int x;")
        self.assertEqual(parser.errors, [])
        self.assertIsNone(program.declarations[0].initializer)

    def test_array_with_size(self):
        program, parser = parse_program("array a[10];")
        self.assertEqual(parser.errors, [])
        self.assertEqual(program.declarations[0].array_size.value, 10)

    def test_array_and_stack_without_size(self):
        program, parser = parse_program("array prices; stack history;")
        self.assertEqual(parser.errors, [])
        self.assertEqual(len(program.declarations), 2)

    def test_object_declaration(self):
        program, parser = parse_program("Car c = new Car(1, 2);")
        self.assertEqual(parser.errors, [])
        decl = program.declarations[0]
        self.assertEqual(decl.var_type.lexeme, "Car")
        self.assertIsInstance(decl.initializer, NewExpr)
        self.assertEqual(len(decl.initializer.arguments), 2)


class TestClasses(unittest.TestCase):
    def test_class_with_inheritance(self):
        program, parser = parse_program(
            "class B extends A { int speed = 60; "
            "func int getSpeed() { return speed; } string name; }"
        )
        self.assertEqual(parser.errors, [])
        cls = program.declarations[0]
        self.assertIsInstance(cls, ClassDecl)
        self.assertEqual(cls.name.lexeme, "B")
        self.assertEqual(cls.parent.lexeme, "A")
        self.assertEqual(len(cls.members), 3)
        self.assertIsInstance(cls.members[0], VarDecl)
        self.assertIsInstance(cls.members[1], FuncDecl)
        self.assertIsInstance(cls.members[2], VarDecl)

    def test_class_without_parent(self):
        program, parser = parse_program("class A { int x; string y; }")
        self.assertEqual(parser.errors, [])
        self.assertIsNone(program.declarations[0].parent)
        self.assertEqual(len(program.declarations[0].members), 2)

    def test_oop_class_declaration_helper(self):
        parser = make_parser(
            "class B extends A { int x; func int getX() { return x; } }"
        )
        cls = parser.parseClassDeclaration()
        self.assertIsInstance(cls, ClassNode)
        self.assertEqual(cls.name.lexeme, "B")
        self.assertEqual(cls.parent_class.lexeme, "A")
        self.assertEqual(len(cls.fields), 1)
        self.assertEqual(len(cls.methods), 1)

    def test_inheritance_clause_helper(self):
        parser = make_parser("extends Parent {")
        parent = parser.parseInheritanceClause()
        self.assertEqual(parent.lexeme, "Parent")
        self.assertEqual(parser.current().type.name, "LBRACE")

        parser = make_parser("{")
        self.assertIsNone(parser.parseInheritanceClause())

    def test_oop_object_creation_helper(self):
        creation = make_parser("new Car(1, 2)").parseObjectCreation()
        self.assertIsInstance(creation, ObjectCreationNode)
        self.assertEqual(creation.class_name.lexeme, "Car")
        self.assertEqual(len(creation.arguments), 2)


class TestStatements(unittest.TestCase):
    def test_do_while_loop(self):
        block = parse_block("{ do { x = x - 1; } while (x > 0); }")
        stmt = block.statements[0]
        self.assertIsInstance(stmt, DoWhileStmt)
        self.assertIsInstance(stmt.body, Block)
        self.assertIsInstance(stmt.condition, BinaryExpr)
        self.assertEqual(stmt.condition.operator.lexeme, ">")
        self.assertEqual(len(stmt.body.statements), 1)

    def test_for_loop(self):
        block = parse_block("{ for (int i = 0; i > 1.5; i = i - 1) { y = i; } }")
        stmt = block.statements[0]
        self.assertIsInstance(stmt, ForStmt)
        self.assertIsInstance(stmt.init, VarDecl)
        self.assertIsInstance(stmt.condition, BinaryExpr)
        self.assertEqual(stmt.condition.operator.lexeme, ">")
        self.assertIsInstance(stmt.update, AssignStmt)
        self.assertIsInstance(stmt.body, Block)
        self.assertEqual(len(stmt.body.statements), 1)

    def test_empty_for_loop_parts(self):
        block = parse_block("{ for ( ; ; ) { x = 1; } }")
        stmt = block.statements[0]
        self.assertIsInstance(stmt, ForStmt)
        self.assertIsNone(stmt.init)
        self.assertIsNone(stmt.condition)
        self.assertIsNone(stmt.update)

    def test_for_loop_expression_init_and_update(self):
        block = parse_block("{ for (x = 0; x > 3; x = x - 1) { } }")
        stmt = block.statements[0]
        self.assertIsInstance(stmt.init, AssignStmt)
        self.assertIsInstance(stmt.update, AssignStmt)

    def test_if_statement(self):
        block = parse_block("{ if (x == 1) { y = 2; } }")
        stmt = block.statements[0]
        self.assertIsInstance(stmt, IfStmt)
        self.assertIsInstance(stmt.condition, BinaryExpr)
        self.assertEqual(stmt.condition.operator.lexeme, "==")
        self.assertIsInstance(stmt.then_block, Block)
        self.assertIsNone(stmt.else_block)

    def test_if_else_statement(self):
        block = parse_block("{ if (x > 0) { y = 1; } else { y = 2; } }")
        stmt = block.statements[0]
        self.assertIsInstance(stmt, IfStmt)
        self.assertIsInstance(stmt.else_block, Block)
        self.assertEqual(len(stmt.then_block.statements), 1)
        self.assertEqual(len(stmt.else_block.statements), 1)

    def test_nested_if_else_statement(self):
        block = parse_block(
            "{ if (x > 0) { if (y > 0) { z = 1; } else { z = 2; } } else { z = 3; } }"
        )
        outer = block.statements[0]
        self.assertIsInstance(outer, IfStmt)
        inner = outer.then_block.statements[0]
        self.assertIsInstance(inner, IfStmt)
        self.assertIsInstance(inner.else_block, Block)
        self.assertIsInstance(outer.else_block, Block)

    def test_nested_for_and_if(self):
        block = parse_block(
            "{ for (int i = 5; i > 0; i = i - 1) { for (int j = 3; j > 0; j = j - 1) { if (i == j) { x = x - 1; } } } }"
        )
        outer_for = block.statements[0]
        self.assertIsInstance(outer_for, ForStmt)
        inner_for = outer_for.body.statements[0]
        self.assertIsInstance(inner_for, ForStmt)
        inner_if = inner_for.body.statements[0]
        self.assertIsInstance(inner_if, IfStmt)
        self.assertIsNone(inner_if.else_block)

    def test_format_ast_indented(self):
        block = parse_block("{ if (x == 1) { y = 2; } }")
        output = format_ast(block)
        self.assertIn("Block\n", output)
        self.assertIn("  statements:\n", output)
        self.assertIn("    IfStmt\n", output)

    def test_assignment(self):
        block = parse_block("{ x = 1 - 2 * 3; }")
        stmt = block.statements[0]
        self.assertIsInstance(stmt, AssignStmt)
        self.assertIsInstance(stmt.value, BinaryExpr)
        self.assertEqual(stmt.value.operator.lexeme, "-")
        self.assertEqual(stmt.value.right.operator.lexeme, "*")

    def test_index_assignment(self):
        stmt = parse_block("{ a[0] = 4; }").statements[0]
        self.assertIsInstance(stmt, AssignStmt)
        self.assertIsInstance(stmt.target, IndexExpr)

    def test_member_assignment(self):
        stmt = parse_block("{ car.speed = 80; }").statements[0]
        self.assertIsInstance(stmt, AssignStmt)
        self.assertIsInstance(stmt.target, MemberExpr)

    def test_function_call_statement(self):
        stmt = parse_block("{ print(1, 2); }").statements[0]
        self.assertIsInstance(stmt, ExprStmt)
        self.assertIsInstance(stmt.expression, CallExpr)
        self.assertEqual(len(stmt.expression.arguments), 2)

    def test_method_call(self):
        stmt = parse_block("{ int t = car.fastTravel(240); }").statements[0]
        self.assertIsInstance(stmt, VarDecl)
        call = stmt.initializer
        self.assertIsInstance(call, CallExpr)
        self.assertIsInstance(call.callee, MemberExpr)

    def test_oop_method_and_field_access_helpers(self):
        receiver = make_parser("car").parse_expression()
        method_parser = make_parser(".fastTravel(240)")
        call = method_parser.parseMethodCall(receiver)
        self.assertIsInstance(call, MethodCallNode)
        self.assertEqual(call.receiver.name, "car")
        self.assertEqual(call.method_name.lexeme, "fastTravel")
        self.assertEqual(len(call.arguments), 1)

        field_parser = make_parser(".speed")
        access = field_parser.parseFieldAccess(receiver)
        self.assertIsInstance(access, FieldAccessNode)
        self.assertEqual(access.field_name.lexeme, "speed")

    def test_return(self):
        block = parse_block("{ return 1; return; }")
        self.assertIsInstance(block.statements[0], ReturnStmt)
        self.assertIsNotNone(block.statements[0].value)
        self.assertIsNone(block.statements[1].value)

    def test_nested_block(self):
        block = parse_block("{ { int x = 1; } }")
        self.assertIsInstance(block.statements[0], Block)


class TestErrors(unittest.TestCase):
    def test_missing_semicolon(self):
        parser = make_parser("{ x = 5 }")
        parser.parse_block()
        self.assertGreater(len(parser.errors), 0)

    def test_missing_closing_brace(self):
        with self.assertRaises(ParseError):
            parse_block("{ x = 5;")

    def test_if_missing_parens(self):
        parser = make_parser("{ if x == 1 { y = 2; } }")
        parser.parse_block()
        self.assertGreater(len(parser.errors), 0)

    def test_for_missing_parens(self):
        parser = make_parser("{ for int i = 0; i > 0; i = i - 1 { } }")
        parser.parse_block()
        self.assertGreater(len(parser.errors), 0)

    def test_invalid_assignment_target(self):
        parser = make_parser("{ 5 = x; }")
        parser.parse_block()
        self.assertGreater(len(parser.errors), 0)

    def test_missing_variable_name(self):
        _, parser = parse_program("int = 5;")
        self.assertEqual(len(parser.errors), 1)

    def test_top_level_garbage(self):
        _, parser = parse_program("= 5;")
        self.assertEqual(len(parser.errors), 1)

    def test_recovery_continues_after_error(self):
        program, parser = parse_program("int = 5; int y = 2;")
        self.assertEqual(len(parser.errors), 1)
        self.assertEqual(len(program.declarations), 1)
        self.assertEqual(program.declarations[0].name.lexeme, "y")


if __name__ == "__main__":
    unittest.main()