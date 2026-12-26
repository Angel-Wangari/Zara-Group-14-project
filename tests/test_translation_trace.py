import unittest

from src.lexer.lexer import Lexer
from src.parser.recursive_descent import Parser
from src.translation.trace import TracingSDTTranslator


class TestTranslationTrace(unittest.TestCase):
    def test_trace_displays_each_nodes_synthesized_attributes(self):
        parser = Parser(Lexer("func void f(int p) { int x = 2 - 1; }").tokenize())
        ast = parser.parse()
        self.assertEqual(parser.errors, [])

        translator = TracingSDTTranslator()
        translator.translate(ast)
        trace = translator.format_trace()

        self.assertIn("LiteralExpr: place='2', code=[]", trace)
        self.assertIn("BinaryExpr: place='t1', code=['t1 = 2 - 1']", trace)
        self.assertIn("Param: place=None, code=[]", trace)
        self.assertIn(
            "VarDecl: place=None, "
            "code=['declare int x', 't1 = 2 - 1', 'x = t1']",
            trace,
        )
        self.assertEqual(translator.get_code(), [
            "func f:",
            "begin_function f(p)",
            "declare int x",
            "t1 = 2 - 1",
            "x = t1",
            "end_function f",
        ])


if __name__ == "__main__":
    unittest.main()
