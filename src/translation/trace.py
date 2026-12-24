"""Translation tracing for synthesized SDT attributes."""

from typing import Optional

from src.parser.ast_nodes import FuncDecl, Node
from src.translation.attributes import SynthesizedAttributes
from src.translation.sdt import SDTTranslator


class TracingSDTTranslator(SDTTranslator):
    """Capture each visited node's synthesized place and code attributes."""

    def __init__(self, scope_manager=None, symbol_table=None) -> None:
        super().__init__(scope_manager=scope_manager, symbol_table=symbol_table)
        self._depth = 0
        self._trace: list[tuple[int, str, Optional[str], list[str]]] = []

    def translate(self, node: Node) -> SynthesizedAttributes:
        self._depth = 0
        self._trace.clear()
        return super().translate(node)

    def visit(self, node: Node) -> SynthesizedAttributes:
        depth = self._depth
        self._depth += 1
        try:
            attributes = super().visit(node)
        finally:
            self._depth -= 1
        self._trace.append(
            (depth, type(node).__name__, attributes.place, list(attributes.code))
        )
        return attributes

    def visit_FuncDecl(self, node: FuncDecl) -> SynthesizedAttributes:
        for parameter in node.params:
            self.visit(parameter)
        return super().visit_FuncDecl(node)

    def format_trace(self) -> str:
        """Format the post-order synthesized attributes for every visited node."""
        return "\n".join(
            f"{'  ' * depth}{node_type}: "
            f"place={place!r}, code={code!r}"
            for depth, node_type, place, code in self._trace
        )
