import unittest

from src.lexer.lexer import Lexer
from src.parser.recursive_descent import Parser
from src.translation.functions_sdt import FunctionSDTTranslator


def translate_source(source: str):
    tokens = Lexer(source).tokenize()
    ast = Parser(tokens).parse()
    translator = FunctionSDTTranslator()
    attrs = translator.translate(ast)
    return translator, attrs


class TestFunctionSDT(unittest.TestCase):
    def test_function_definition_distinguishes_params_and_locals(self):
        source = """
        int g = 10;
        func int diff(int a, int b) {
            int result = a - b;
            return result;
        }
        """
        translator, attrs = translate_source(source)
        code = attrs.code

        self.assertIn("declare global int g", code)
        self.assertIn("func diff:", code)
        self.assertIn("begin_function diff(a, b)", code)
        self.assertIn("param_decl int a", code)
        self.assertIn("param_decl int b", code)
        self.assertIn("declare local int result", code)
        self.assertIn("return result", code)
        self.assertIn("end_function diff", code)

        kinds = {(m["name"], m["kind"]) for m in translator.symbol_metadata}
        self.assertIn(("g", "global"), kinds)
        self.assertIn(("a", "parameter"), kinds)
        self.assertIn(("b", "parameter"), kinds)
        self.assertIn(("result", "local"), kinds)

    def test_function_call_evaluates_args_emits_param_and_call(self):
        source = """
        func int sub(int x, int y) {
            return x - y;
        }
        func void main() {
            int r = sub(10, 4 - 1);
        }
        """
        _, attrs = translate_source(source)
        code = attrs.code

        self.assertIn("t2 = 4 - 1", code)
        self.assertIn("param 10", code)
        self.assertIn("param t2", code)
        self.assertIn("t3 = call sub, 2", code)
        self.assertIn("r = t3", code)

        # Ensure argument expression evaluates before param passing and call
        self.assertLess(code.index("t2 = 4 - 1"), code.index("param t2"))
        self.assertLess(code.index("param 10"), code.index("t3 = call sub, 2"))
        self.assertLess(code.index("param t2"), code.index("t3 = call sub, 2"))

    def test_void_return_and_nested_scope_shadowing(self):
        source = """
        func void check() {
            int x = 1;
            if (x > 0) {
                int x = 2;
            }
            return;
        }
        """
        translator, attrs = translate_source(source)
        self.assertIn("return", attrs.code)
        x_entries = [m for m in translator.symbol_metadata if m["name"] == "x"]
        self.assertEqual(len(x_entries), 2)
        self.assertTrue(all(e["kind"] == "local" for e in x_entries))


if __name__ == "__main__":
    unittest.main()