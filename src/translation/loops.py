from dataclasses import dataclass
from typing import List, NamedTuple, Optional

from lexer.tokens import Token
from parser.ast_nodes import Node
from src.translation.attributes import SynthesizedAttributes
from src.translation.sdt import SDTTranslator


class TranslationError(Exception):
    pass


@dataclass
class BreakStmt(Node):
    token: Optional[Token] = None


@dataclass
class ContinueStmt(Node):
    token: Optional[Token] = None


class LoopLabels(NamedTuple):
    continue_label: str
    break_label: str


class LoopTranslationMixin:
    """SDT rules for do-while and for loops, with break/continue label management.

    Put it before SDTTranslator in the class bases so these visit methods win.
    """

    def translate(self, node: Node) -> SynthesizedAttributes:
        self._loop_stack: List[LoopLabels] = []
        return super().translate(node)

    def _loops(self) -> List[LoopLabels]:
        if not hasattr(self, "_loop_stack"):
            self._loop_stack = []
        return self._loop_stack

    def _translate_loop_body(self, body: Node, continue_label: str, break_label: str):
        loops = self._loops()
        loops.append(LoopLabels(continue_label, break_label))
        try:
            return self.visit(body)
        finally:
            loops.pop()

    def visit_DoWhileStmt(self, node) -> SynthesizedAttributes:
        body_label = self.labels.new_label()
        condition_label = self.labels.new_label()
        end_label = self.labels.new_label()

        result = SynthesizedAttributes()
        result.emit(f"{body_label}:")
        result.extend(self._translate_loop_body(node.body, condition_label, end_label))
        result.emit(f"{condition_label}:")
        condition = self.visit(node.condition)
        result.extend(condition)
        result.emit(f"if {self._operand(node.condition, condition)} goto {body_label}")
        result.emit(f"{end_label}:")
        result.next_label = end_label
        return result

    def visit_ForStmt(self, node) -> SynthesizedAttributes:
        test_label = self.labels.new_label()
        body_label = self.labels.new_label() if node.condition is not None else None
        update_label = self.labels.new_label()
        end_label = self.labels.new_label()

        result = SynthesizedAttributes()
        if node.init is not None:
            result.extend(self.visit(node.init))
        result.emit(f"{test_label}:")
        if node.condition is not None:
            condition = self.visit(node.condition)
            result.extend(condition)
            result.emit(f"if {self._operand(node.condition, condition)} goto {body_label}")
            result.emit(f"goto {end_label}")
            result.emit(f"{body_label}:")
        result.extend(self._translate_loop_body(node.body, update_label, end_label))
        result.emit(f"{update_label}:")
        if node.update is not None:
            result.extend(self.visit(node.update))
        result.emit(f"goto {test_label}")
        result.emit(f"{end_label}:")
        result.next_label = end_label
        return result

    def visit_BreakStmt(self, node) -> SynthesizedAttributes:
        loops = self._loops()
        if not loops:
            raise TranslationError("'break' used outside a loop")
        return SynthesizedAttributes(code=[f"goto {loops[-1].break_label}"])

    def visit_ContinueStmt(self, node) -> SynthesizedAttributes:
        loops = self._loops()
        if not loops:
            raise TranslationError("'continue' used outside a loop")
        return SynthesizedAttributes(code=[f"goto {loops[-1].continue_label}"])


class LoopTranslator(LoopTranslationMixin, SDTTranslator):
    pass