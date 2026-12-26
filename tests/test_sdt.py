import unittest

from src.lexer.lexer import Lexer
from src.parser.ast_nodes import Program
from src.parser.recursive_descent import Parser
from src.translation.sdt import SDTTranslator


def parse(source):
    parser = Parser(Lexer(source).tokenize())
    tree = parser.parse()
    if parser.errors:
        raise AssertionError(parser.errors)
    return tree


def translate(node):
    translator = SDTTranslator()
    attributes = translator.translate(node)
    return translator.get_code(), attributes


def first_statement(source):
    tree = parse(source)
    return tree.declarations[0].body.statements[0]


class TestSDTTranslator(unittest.TestCase):
    def test_program_emits_declarations_in_source_order(self):
        tree = parse("int first = 1; int second = 2;")
        self.assertIsInstance(tree, Program)

        code, _ = translate(tree)

        self.assertEqual(code, [
            "declare int first",
            "first = 1",
            "declare int second",
            "second = 2",
        ])

    def test_block_emits_statements_in_source_order(self):
        tree = parse("func void f() { x = 1; y = x; }")
        code, _ = translate(tree.declarations[0].body)

        self.assertEqual(code, ["x = 1", "y = x"])

    def test_literal_and_variable_expressions_have_places_without_code(self):
        literal_tree = parse("func void f() { int value = 7; }")
        literal = literal_tree.declarations[0].body.statements[0].initializer
        literal_code, literal_attributes = translate(literal)

        variable_tree = parse("func void f() { int value = other; }")
        variable = variable_tree.declarations[0].body.statements[0].initializer
        variable_code, variable_attributes = translate(variable)

        self.assertEqual(literal_code, [])
        self.assertEqual(literal_attributes.place, "7")
        self.assertEqual(variable_code, [])
        self.assertEqual(variable_attributes.place, "other")

    def test_unary_expression_emits_one_instruction(self):
        statement = first_statement("func void f() { int value = -number; }")
        code, attributes = translate(statement.initializer)

        self.assertEqual(code, ["t1 = -number"])
        self.assertEqual(attributes.place, "t1")

    def test_binary_expression_emits_children_before_parent(self):
        statement = first_statement("func void f() { int value = a - b * c; }")
        code, attributes = translate(statement.initializer)

        self.assertEqual(code, ["t1 = b * c", "t2 = a - t1"])
        self.assertEqual(attributes.place, "t2")

    def test_index_expression_emits_element_load(self):
        statement = first_statement(
            "func void f() { int value = values[2]; }"
        )
        code, attributes = translate(statement.initializer)

        self.assertEqual(code, ["t1 = values[2]"])
        self.assertEqual(attributes.place, "t1")

    def test_member_expression_synthesizes_member_place(self):
        statement = first_statement(
            "func void f() { int value = object.field; }"
        )
        code, attributes = translate(statement.initializer)

        self.assertEqual(code, [])
        self.assertEqual(attributes.place, "object.field")

    def test_call_expression_emits_parameters_and_call(self):
        statement = first_statement("func void f() { int value = sum(2, other); }")
        code, attributes = translate(statement.initializer)

        self.assertEqual(code, [
            "param 2",
            "param other",
            "t1 = call sum, 2",
        ])
        self.assertEqual(attributes.place, "t1")

    def test_new_expression_emits_allocation(self):
        statement = first_statement(
            "func void f() { Widget value = new Widget(); }"
        )
        code, attributes = translate(statement.initializer)

        self.assertEqual(code, ["t1 = new Widget"])
        self.assertEqual(attributes.place, "t1")

    def test_assignment_emits_expression_then_store(self):
        statement = first_statement("func void f() { value = a - 1; }")
        code, _ = translate(statement)

        self.assertEqual(code, ["t1 = a - 1", "value = t1"])

    def test_expression_statement_emits_call(self):
        statement = first_statement("func void f() { consume(value); }")
        code, _ = translate(statement)

        self.assertEqual(code, ["param value", "t1 = call consume, 1"])

    def test_variable_declaration_emits_initializer(self):
        statement = first_statement("func void f() { int value = a - 1; }")
        code, _ = translate(statement)

        self.assertEqual(code, [
            "declare int value",
            "t1 = a - 1",
            "value = t1",
        ])

    def test_array_declaration_emits_size(self):
        tree = parse("array values[3];")
        code, _ = translate(tree.declarations[0])

        self.assertEqual(code, ["declare array values", "values.size = 3"])

    def test_if_statement_emits_conditional_branches(self):
        statement = first_statement(
            "func void f() { if (x > 0) { y = 1; } }"
        )
        code, _ = translate(statement)

        self.assertEqual(code, [
            "t1 = x > 0",
            "if t1 goto L1",
            "goto L2",
            "L1:",
            "y = 1",
            "L2:",
        ])

    def test_if_else_statement_emits_both_branches(self):
        statement = first_statement(
            "func void f() { if (x > 0) { y = 1; } else { y = 2; } }"
        )
        code, _ = translate(statement)

        self.assertEqual(code, [
            "t1 = x > 0",
            "if t1 goto L1",
            "goto L2",
            "L1:",
            "y = 1",
            "goto L3",
            "L2:",
            "y = 2",
            "L3:",
        ])

    def test_for_loop_emits_test_body_update_and_exit(self):
        statement = first_statement(
            "func void f() { "
            "for (int i = 0; i > 0; i = i - 1) { x = i; } "
            "}"
        )
        code, _ = translate(statement)

        self.assertEqual(code, [
            "declare int i",
            "i = 0",
            "L1:",
            "t1 = i > 0",
            "if t1 goto L2",
            "goto L4",
            "L2:",
            "x = i",
            "L3:",
            "t2 = i - 1",
            "i = t2",
            "goto L1",
            "L4:",
        ])

    def test_do_while_emits_body_before_condition(self):
        statement = first_statement(
            "func void f() { do { x = 1; } while (x > 0); }"
        )
        code, _ = translate(statement)

        self.assertEqual(code, [
            "L1:",
            "x = 1",
            "L2:",
            "t1 = x > 0",
            "if t1 goto L1",
        ])

    def test_return_without_value_emits_return(self):
        statement = first_statement("func void f() { return; }")
        code, _ = translate(statement)

        self.assertEqual(code, ["return"])

    def test_return_with_value_emits_expression_and_return(self):
        statement = first_statement("func int f() { return a - 1; }")
        code, _ = translate(statement)

        self.assertEqual(code, ["t1 = a - 1", "return t1"])

    def test_function_emits_definition_body_and_end(self):
        tree = parse("func int f(int value) { return value; }")
        code, _ = translate(tree.declarations[0])

        self.assertEqual(code, [
            "func f:",
            "begin_function f(value)",
            "return value",
            "end_function f",
        ])

    def test_class_emits_members_and_end(self):
        tree = parse("class Box { int value = 1; }")
        code, _ = translate(tree.declarations[0])

        self.assertEqual(code, [
            "class Box:",
            "declare int value",
            "value = 1",
            "end_class Box",
        ])


if __name__ == "__main__":
    unittest.main()
