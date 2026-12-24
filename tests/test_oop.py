import unittest

from src.lexer.tokens import Token, TokenType
from src.parser.ast_nodes import (
    AssignStmt,
    Block,
    CallExpr,
    ClassDecl,
    FuncDecl,
    LiteralExpr,
    MemberExpr,
    NewExpr,
    Param,
    Program,
    ReturnStmt,
    VarDecl,
    VariableExpr,
)
from src.ir.zara_tac_generator import ZaraTACGenerator
from src.oop.class_table import ClassTable


def tok(lexeme: str, token_type: TokenType = TokenType.IDENTIFIER, line: int = 1) -> Token:
    return Token(token_type, lexeme, line, 1)


class TestOOPObjectLayoutAndTAC(unittest.TestCase):
    def _build_inheritance_ast(self):
        # class Animal { int age; void speak() { return; } void eat() { return; } }
        animal = ClassDecl(
            name=tok("Animal"),
            parent=None,
            members=[
                VarDecl(var_type=tok("int"), name=tok("age")),
                FuncDecl(
                    return_type=tok("void"),
                    name=tok("speak"),
                    params=[],
                    body=Block(statements=[ReturnStmt(token=tok("return"), value=None)]),
                ),
                FuncDecl(
                    return_type=tok("void"),
                    name=tok("eat"),
                    params=[],
                    body=Block(statements=[ReturnStmt(token=tok("return"), value=None)]),
                ),
            ],
        )

        # class Dog extends Animal { int breed; void Dog(int a, int b) { ... } void speak() { return; } }
        dog = ClassDecl(
            name=tok("Dog"),
            parent=tok("Animal"),
            members=[
                VarDecl(var_type=tok("int"), name=tok("breed")),
                FuncDecl(
                    return_type=tok("void"),
                    name=tok("Dog"),
                    params=[
                        Param(param_type=tok("int"), name=tok("a")),
                        Param(param_type=tok("int"), name=tok("b")),
                    ],
                    body=Block(statements=[ReturnStmt(token=tok("return"), value=None)]),
                ),
                FuncDecl(
                    return_type=tok("void"),
                    name=tok("speak"),
                    params=[],
                    body=Block(statements=[ReturnStmt(token=tok("return"), value=None)]),
                ),
            ],
        )
        return animal, dog

    def test_object_layout_includes_parent_fields_first(self):
        animal, dog = self._build_inheritance_ast()
        ct = ClassTable()
        ct.register(animal)
        ct.register(dog)
        ct.validate()

        self.assertEqual(ct.get_layout("Animal"), {"age": 0})
        self.assertEqual(ct.get_object_size("Animal"), 4)
        self.assertEqual(ct.get_layout("Dog"), {"age": 0, "breed": 4})
        self.assertEqual(ct.get_object_size("Dog"), 8)
        self.assertEqual(ct.get_field_offset("Dog", "age"), 0)
        self.assertEqual(ct.get_field_offset("Dog", "breed"), 4)

    def test_method_lookup_checks_child_then_parent(self):
        animal, dog = self._build_inheritance_ast()
        ct = ClassTable()
        ct.register(animal)
        ct.register(dog)

        # Overridden in Dog -> resolves to Dog
        cls_speak, _ = ct.lookup_method("Dog", "speak")
        self.assertEqual(cls_speak, "Dog")

        # Inherited from Animal -> resolves to Animal
        cls_eat, _ = ct.lookup_method("Dog", "eat")
        self.assertEqual(cls_eat, "Animal")

    def test_new_expr_tac_allocation_and_constructor_call(self):
        animal, dog = self._build_inheritance_ast()
        ct = ClassTable()
        ct.register(animal)
        ct.register(dog)

        gen = ZaraTACGenerator(class_table=ct)
        program = Program(
            declarations=[
                VarDecl(
                    var_type=tok("Dog"),
                    name=tok("d"),
                    initializer=NewExpr(
                        class_name=tok("Dog"),
                        arguments=[
                            LiteralExpr(value=3, token=tok("3")),
                            LiteralExpr(value=7, token=tok("7")),
                        ],
                    ),
                )
            ]
        )
        gen.generate(program)
        lines = [str(i) for i in gen.instructions]
        self.assertEqual(
            lines,
            [
                "t0 = new Dog, 8",
                "param t0",
                "param 3",
                "param 7",
                "call Dog.Dog, 3",
                "d = t0",
            ],
        )

    def test_method_call_and_field_offset_load_store_tac(self):
        animal, dog = self._build_inheritance_ast()
        ct = ClassTable()
        ct.register(animal)
        ct.register(dog)

        gen = ZaraTACGenerator(class_table=ct)
        program = Program(
            declarations=[
                VarDecl(
                    var_type=tok("Dog"),
                    name=tok("d"),
                    initializer=NewExpr(class_name=tok("Dog"), arguments=[]),
                ),
                # d.age = 5  (parent field at offset 0)
                AssignStmt(
                    token=tok("="),
                    target=MemberExpr(obj=VariableExpr(token=tok("d"), name=tok("d")), member=tok("age")),
                    value=LiteralExpr(value=5, token=tok("5")),
                ),
                # d.breed = 12 (child field at offset 4)
                AssignStmt(
                    token=tok("="),
                    target=MemberExpr(obj=VariableExpr(token=tok("d"), name=tok("d")), member=tok("breed")),
                    value=LiteralExpr(value=12, token=tok("12")),
                ),
                # int x = d.breed
                VarDecl(
                    var_type=tok("int"),
                    name=tok("x"),
                    initializer=MemberExpr(obj=VariableExpr(token=tok("d"), name=tok("d")), member=tok("breed")),
                ),
                # d.speak() -> Dog.speak
                CallExpr(
                    token=tok("("),
                    callee=MemberExpr(obj=VariableExpr(token=tok("d"), name=tok("d")), member=tok("speak")),
                    arguments=[],
                ),
                # d.eat(1, 2) -> Animal.eat
                CallExpr(
                    token=tok("("),
                    callee=MemberExpr(obj=VariableExpr(token=tok("d"), name=tok("d")), member=tok("eat")),
                    arguments=[
                        LiteralExpr(value=1, token=tok("1")),
                        LiteralExpr(value=2, token=tok("2")),
                    ],
                ),
            ]
        )
        gen.generate(program)
        lines = [str(i) for i in gen.instructions]
        self.assertIn("*(d + 0) = 5", lines)
        self.assertIn("*(d + 4) = 12", lines)
        self.assertIn("t1 = *(d + 4)", lines)
        self.assertIn("x = t1", lines)
        self.assertIn("t2 = call Dog.speak, 1", lines)
        self.assertIn("t3 = call Animal.eat, 3", lines)


if __name__ == "__main__":
    unittest.main()
