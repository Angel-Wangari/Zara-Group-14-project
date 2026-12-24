import unittest

from src.lexer.lexer import Lexer
from src.parser.ast_nodes import Node
from src.parser.bottom_up import LRParser, build_zara_rules, generate_slr_tables
from src.parser.recursive_descent import Parser
from src.semantic.type_checker import SemanticAnalyzer


class RecordingAnalyzer(SemanticAnalyzer):
    def __init__(self):
        self.visited = []

    def visit(self, node: Node):
        self.visited.append(type(node).__name__)
        return super().visit(node)

    def _infer_type(self, node):
        if node is not None:
            self.visited.append(type(node).__name__)
        return super()._infer_type(node)

    def generic_visit(self, node: Node) -> None:
        super().generic_visit(node)


class TestSemanticAnalyzer(unittest.TestCase):
    def test_traverses_recursive_descent_ast_nodes(self):
        source = """
            int global = 1;
            array values[10];
            Car car = new Car();
            func void print(int value) { return; }
            class Car {
                int speed;
                func void move(int delta) {
                    int i = 0;
                    if (i > 0) { i = i - 1; } else { i = i - 2; }
                    for (; i > 0; i = i - 1) { car.speed = values[i]; }
                    do { i = i - 1; } while (i > 0);
                    print(-i);
                    return;
                }
            }
        """
        tree = Parser(Lexer(source).tokenize()).parse()
        analyzer = RecordingAnalyzer()

        analyzer.analyze(tree)

        self.assertIn("Program", analyzer.visited)
        self.assertIn("ClassDecl", analyzer.visited)
        self.assertIn("FuncDecl", analyzer.visited)
        self.assertIn("IfStmt", analyzer.visited)
        self.assertIn("ForStmt", analyzer.visited)
        self.assertIn("DoWhileStmt", analyzer.visited)
        self.assertIn("IndexExpr", analyzer.visited)
        self.assertIn("MemberExpr", analyzer.visited)
        self.assertIn("CallExpr", analyzer.visited)
        self.assertIn("UnaryExpr", analyzer.visited)
        self.assertIn("ReturnStmt", analyzer.visited)

    def test_traverses_bottom_up_parser_ast(self):
        productions, actions, gotos, _ = generate_slr_tables(build_zara_rules())
        parser = LRParser(productions, actions, gotos)
        tree = parser.parse(Lexer("int count = 2 - 1;").tokenize())
        analyzer = RecordingAnalyzer()

        analyzer.analyze(tree)

        self.assertIn("Program", analyzer.visited)
        self.assertIn("BinaryExpr", analyzer.visited)
        self.assertEqual(analyzer.visited.count("LiteralExpr"), 4)

    def test_node_specific_visitor_can_override_dispatch(self):
        class LiteralAnalyzer(SemanticAnalyzer):
            def __init__(self):
                self.values = []

            def visit_LiteralExpr(self, node):
                self.values.append(node.value)
                return super().visit_LiteralExpr(node)

        tree = Parser(Lexer("int answer = 42;").tokenize()).parse()
        analyzer = LiteralAnalyzer()

        analyzer.analyze(tree)

        self.assertEqual(analyzer.values, [42])

    def test_visit_rejects_non_ast_values(self):
        with self.assertRaisesRegex(TypeError, "AST Node"):
            SemanticAnalyzer().visit("not an AST")


if __name__ == "__main__":
    unittest.main()
