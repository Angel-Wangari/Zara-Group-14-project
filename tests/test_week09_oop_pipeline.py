import unittest
from pathlib import Path

from src.lexer.lexer import Lexer
from src.lexer.tokens import TokenType
from src.parser.ast_nodes import ClassDecl, FuncDecl, VarDecl
from src.parser.bottom_up import LRParser, build_zara_rules, generate_slr_tables
from src.parser.recursive_descent import Parser
from src.ir.zara_tac_generator import ZaraTACGenerator
from src.semantic.errors import (
    FunctionValidationError,
    SemanticError,
    TypeMismatchError,
    UndeclaredSymbolError,
)
from src.semantic.extended_analyzer import ExtendedSemanticAnalyzer

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
PRODUCTIONS, ACTIONS, GOTOS, _ = generate_slr_tables(build_zara_rules())

VALID = ["week09_class_hierarchy", "week09_inheritance_override", "week09_objects_and_calls"]


def sample(name, folder="valid"):
    return (SAMPLES / folder / f"{name}.zara").read_text(encoding="utf-8")


def text(node):
    return node if isinstance(node, str) else node.lexeme


def parse(source):
    parser = Parser(Lexer(source).tokenize())
    tree = parser.parse()
    assert not parser.errors, parser.errors
    return tree


def analyze(source):
    return ExtendedSemanticAnalyzer().analyze(parse(source))


def tac(source):
    tree = parse(source)
    ExtendedSemanticAnalyzer().analyze(tree)
    generator = ZaraTACGenerator()
    generator.generate(tree)
    return [i.format() for i in generator.instructions]


def main_body(lines):
    return lines[lines.index("func_begin main"):lines.index("func_end main")]


class TestLexing(unittest.TestCase):

    def test_class_keywords_and_dot(self):
        types = [t.type for t in Lexer("class B extends A { A a = new A(); a.f(); }").tokenize()]
        for expected in (TokenType.CLASS, TokenType.EXTENDS, TokenType.NEW, TokenType.DOT):
            self.assertIn(expected, types)

    def test_class_names_are_identifiers(self):
        tokens = Lexer("class Dog extends Animal { }").tokenize()
        self.assertEqual(
            [t.type for t in tokens[:5]],
            [TokenType.CLASS, TokenType.IDENTIFIER, TokenType.EXTENDS, TokenType.IDENTIFIER, TokenType.LBRACE],
        )

    def test_keywords_inside_longer_names_stay_identifiers(self):
        types = [t.type for t in Lexer("newCar classic extendsAll").tokenize()[:3]]
        self.assertEqual(types, [TokenType.IDENTIFIER] * 3)

    def test_valid_samples_have_no_lexical_errors(self):
        for name in VALID:
            with self.subTest(sample=name):
                tokens = Lexer(sample(name)).tokenize()
                self.assertNotIn(TokenType.INVALID, [t.type for t in tokens])


class TestParsing(unittest.TestCase):

    def test_class_with_parent_fields_and_methods(self):
        tree = parse(sample("week09_objects_and_calls"))
        account, savings = tree.declarations[0], tree.declarations[1]
        self.assertIsInstance(account, ClassDecl)
        self.assertEqual((text(account.name), account.parent), ("Account", None))
        self.assertEqual((text(savings.name), text(savings.parent)), ("Savings", "Account"))
        fields = [m for m in savings.members if isinstance(m, VarDecl)]
        methods = [m for m in savings.members if isinstance(m, FuncDecl)]
        self.assertEqual(([text(f.name) for f in fields], [text(m.name) for m in methods]),
                         (["rate"], ["interest"]))

    def test_object_creation_node(self):
        main = parse(sample("week09_class_hierarchy")).declarations[-1]
        creation = main.body.statements[0].initializer
        self.assertEqual(type(creation).__name__, "NewExpr")
        self.assertEqual(text(creation.class_name), "SportsCar")
        self.assertEqual(creation.arguments, [])

    def test_method_call_node(self):
        main = parse(sample("week09_class_hierarchy")).declarations[-1]
        call = main.body.statements[1].initializer
        self.assertEqual(type(call).__name__, "CallExpr")
        self.assertEqual(type(call.callee).__name__, "MemberExpr")
        self.assertEqual(text(call.callee.member), "travelTime")
        self.assertEqual(len(call.arguments), 1)

    def test_field_access_node(self):
        main = parse(sample("week09_class_hierarchy")).declarations[-1]
        access = main.body.statements[3].initializer
        self.assertEqual(type(access).__name__, "MemberExpr")
        self.assertEqual(text(access.member), "doors")

    def test_both_parsers_build_the_same_ast(self):
        for name in VALID:
            with self.subTest(sample=name):
                source = sample(name)
                bottom_up = LRParser(PRODUCTIONS, ACTIONS, GOTOS).parse(Lexer(source).tokenize())
                self.assertEqual(parse(source), bottom_up)

    def test_missing_brace_is_a_syntax_error(self):
        parser = Parser(Lexer("class A { int x = 1;").tokenize())
        parser.parse()
        self.assertTrue(parser.errors)


class TestSemanticChecks(unittest.TestCase):

    def test_valid_samples_pass(self):
        for name in VALID:
            with self.subTest(sample=name):
                self.assertIsNone(analyze(sample(name)))

    def test_cyclic_inheritance(self):
        with self.assertRaisesRegex(SemanticError, "Cyclic inheritance"):
            analyze(sample("week09_cyclic_inheritance", "invalid"))

    def test_class_extending_itself(self):
        with self.assertRaisesRegex(SemanticError, "Cyclic inheritance"):
            analyze("class A extends A { }")

    def test_unknown_parent_class(self):
        with self.assertRaisesRegex(SemanticError, "Unknown parent class 'Machine'"):
            analyze(sample("week09_unknown_parent", "invalid"))

    def test_undefined_field_or_method(self):
        with self.assertRaisesRegex(UndeclaredSymbolError, "total"):
            analyze(sample("week09_undefined_member", "invalid"))

    def test_wrong_argument_count_on_a_method_call(self):
        with self.assertRaisesRegex(FunctionValidationError, "expects 2 argument"):
            analyze(sample("week09_wrong_method_arguments", "invalid"))

    def test_wrong_argument_type_on_a_method_call(self):
        source = ('class A { func int f(int a) { return a; } } '
                  'func void m() { A a = new A(); int r = a.f("s"); }')
        with self.assertRaisesRegex(TypeMismatchError, "argument 1 to 'f'"):
            analyze(source)

    def test_field_assignment_type_is_checked(self):
        source = 'class A { int x = 1; } func void m() { A a = new A(); a.x = "s"; }'
        with self.assertRaises(TypeMismatchError):
            analyze(source)

    def test_creating_an_undeclared_class(self):
        with self.assertRaises(UndeclaredSymbolError):
            analyze("func void m() { Ghost g = new Ghost(); }")

    def test_inherited_method_can_be_called_on_a_child(self):
        source = ("class A { func int f(int a) { return a; } } class B extends A { } "
                  "func void m() { B b = new B(); int r = b.f(2); }")
        self.assertIsNone(analyze(source))

    def test_child_may_override_a_parent_method(self):
        source = ("class A { func int f(int a) { return a; } } "
                  "class B extends A { func int f(int a) { return a * 2; } } "
                  "func void m() { B b = new B(); int r = b.f(1); }")
        self.assertIsNone(analyze(source))


class TestObjectCreationTAC(unittest.TestCase):

    def test_allocation_size_includes_inherited_fields(self):
        lines = tac(sample("week09_class_hierarchy"))
        self.assertIn("t3 = new SportsCar, 16", lines)

    def test_sizes_grow_with_each_added_field(self):
        lines = tac(sample("week09_inheritance_override"))
        self.assertIn("t0 = new Animal, 4", lines)
        self.assertIn("t1 = new Dog, 8", lines)
        self.assertIn("t2 = new Bird, 4", lines)

    def test_allocation_result_is_stored_in_the_variable(self):
        lines = main_body(tac(sample("week09_class_hierarchy")))
        self.assertEqual(lines[1:3], ["t3 = new SportsCar, 16", "racer = t3"])

    def test_each_object_is_allocated_once(self):
        lines = tac(sample("week09_objects_and_calls"))
        self.assertEqual(len([l for l in lines if "= new " in l]), 3)


class TestMethodCallTAC(unittest.TestCase):

    def test_receiver_is_passed_first(self):
        lines = tac(sample("week09_class_hierarchy"))
        self.assertEqual(
            lines[lines.index("param racer"):lines.index("param racer") + 3],
            ["param racer", "param 240", "t4 = call Vehicle.travelTime, 2"],
        )

    def test_arguments_follow_the_receiver_in_order(self):
        lines = tac(sample("week09_objects_and_calls"))
        start = lines.index("param fund")
        self.assertEqual(
            lines[start:start + 4],
            ["param fund", "param 20", "param 1", "t10 = call Account.withdraw, 3"],
        )

    def test_inherited_method_resolves_to_the_parent(self):
        lines = tac(sample("week09_class_hierarchy"))
        self.assertIn("t4 = call Vehicle.travelTime, 2", lines)
        self.assertIn("t5 = call SportsCar.fastTravel, 2", lines)

    def test_overriding_method_resolves_to_the_child_first(self):
        lines = tac(sample("week09_inheritance_override"))
        self.assertIn("t3 = call Animal.sound, 1", lines)
        self.assertIn("t4 = call Dog.sound, 1", lines)
        self.assertIn("t6 = call Bird.sound, 1", lines)

    def test_method_not_overridden_resolves_to_the_parent(self):
        lines = tac(sample("week09_inheritance_override"))
        self.assertIn("t5 = call Animal.describe, 1", lines)

    def test_call_count_equals_the_number_of_params_before_it(self):
        for name in VALID:
            with self.subTest(sample=name):
                lines = tac(sample(name))
                for index, line in enumerate(lines):
                    if "= call " in line:
                        count = int(line.rsplit(",", 1)[1])
                        before = 0
                        while index - 1 - before >= 0 and lines[index - 1 - before].startswith("param "):
                            before += 1
                        self.assertEqual(before, count, line)

    def test_call_result_is_stored_in_a_temporary_then_the_variable(self):
        lines = tac(sample("week09_class_hierarchy"))
        index = lines.index("t4 = call Vehicle.travelTime, 2")
        self.assertEqual(lines[index + 1], "a = t4")

    def test_plain_function_call_with_object_arguments(self):
        lines = tac(sample("week09_objects_and_calls"))
        index = lines.index("t13 = call total, 2")
        self.assertEqual(lines[index - 2:index], ["param plain", "param other"])


class TestFieldTAC(unittest.TestCase):

    def test_inherited_field_load_uses_the_parent_offset(self):
        lines = tac(sample("week09_class_hierarchy"))
        self.assertIn("t6 = *(racer + 8)", lines)

    def test_own_field_store_comes_after_inherited_fields(self):
        lines = tac(sample("week09_class_hierarchy"))
        self.assertIn("*(racer + 12) = 5", lines)

    def test_store_into_a_child_field(self):
        lines = tac(sample("week09_objects_and_calls"))
        self.assertIn("*(fund + 4) = 3", lines)

    def test_every_method_gets_a_class_qualified_name(self):
        lines = tac(sample("week09_class_hierarchy"))
        for name in ("Vehicle.travelTime", "Car.seats", "SportsCar.fastTravel"):
            self.assertIn(f"func_begin {name}", lines)


if __name__ == "__main__":
    unittest.main()