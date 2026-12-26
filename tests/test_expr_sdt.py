import unittest

from src.lexer.tokens import Token, TokenType
from src.parser.ast_nodes import AssignStmt, BinaryExpr, VariableExpr
from src.lexer.lexer import Lexer
from src.parser.recursive_descent import Parser
from src.semantic.errors import UndeclaredSymbolError
from src.semantic.scope_manager import ScopeManager
from src.symbol_table.symbol import DataType, Kind, Symbol
from src.translation.expr_translator import ExprSDTTranslator


def parse_program(source: str):
    wrapped = f"func void main() {{ {source} }}"
    return Parser(Lexer(wrapped).tokenize()).parse()


class TestExprSDTTranslator(unittest.TestCase):
    def setUp(self):
        self.scope_manager = ScopeManager()
        self.scope_manager.define(Symbol(name="a", kind=Kind.VARIABLE, data_type=DataType.INTEGER))
        self.scope_manager.define(Symbol(name="b", kind=Kind.VARIABLE, data_type=DataType.INTEGER))
        self.scope_manager.define(Symbol(name="c", kind=Kind.VARIABLE, data_type=DataType.INTEGER))
        self.scope_manager.define(Symbol(name="d", kind=Kind.VARIABLE, data_type=DataType.INTEGER))
        self.scope_manager.define(Symbol(name="x", kind=Kind.VARIABLE, data_type=DataType.FLOAT))
        self.scope_manager.define(
            Symbol(
                name="arr",
                kind=Kind.VARIABLE,
                data_type=DataType.ARRAY,
                size=4,
                element_type=DataType.INTEGER,
            )
        )
        self.scope_manager.define(
            Symbol(
                name="stk",
                kind=Kind.VARIABLE,
                data_type=DataType.STACK,
                element_type=DataType.INTEGER,
            )
        )
        self.translator = ExprSDTTranslator(scope_manager=self.scope_manager)

    def test_arithmetic_precedence_and_temp_reuse(self):
        tok_a = Token(TokenType.IDENTIFIER, "a", 1, 1)
        tok_b = Token(TokenType.IDENTIFIER, "b", 1, 5)
        tok_c = Token(TokenType.IDENTIFIER, "c", 1, 9)
        tok_plus = type("Op", (), {"lexeme": "+"})()
        tok_mul = type("Op", (), {"lexeme": "*"})()
        expr = AssignStmt(
            token=tok_a,
            target=VariableExpr(token=tok_a, name="a"),
            value=BinaryExpr(
                left=VariableExpr(token=tok_a, name="a"),
                operator=tok_plus,
                right=BinaryExpr(
                    left=VariableExpr(token=tok_b, name="b"),
                    operator=tok_mul,
                    right=VariableExpr(token=tok_c, name="c"),
                ),
            ),
        )
        attrs = self.translator.translate(expr)
        self.assertEqual(
            attrs.code,
            [
                "t1 = b * c",
                "t1 = a + t1",
                "a = t1",
            ],
        )

    def test_relational_operator_sets_boolean_type(self):
        tree = parse_program("a > b;")
        expr = tree.declarations[0].body.statements[0].expression
        attrs = self.translator.translate(expr)
        self.assertEqual(attrs.code, ["t1 = a > b"])
        self.assertEqual(attrs.type_name, "boolean")

    def test_assignment_rejects_undeclared_variable_via_symbol_lookup(self):
        tree = parse_program("missing = 1;")
        with self.assertRaises(UndeclaredSymbolError):
            self.translator.translate(tree)

    def test_array_and_stack_indexing_hooks(self):
        arr_tree = parse_program("a = arr[0]; arr[1] = b;")
        arr_attrs = self.translator.translate(arr_tree)
        self.assertEqual(
            arr_attrs.code[2:-1],
            [
                "t1 = arr[0]",
                "a = t1",
                "arr[1] = b",
            ],
        )

        stk_tree = parse_program("a = stk[0];")
        stk_attrs = self.translator.translate(stk_tree)
        self.assertEqual(stk_attrs.code[2:-1], ["t1 = stack_get(stk, 0)", "a = t1"])
