from src.translation.attributes import SynthesizedAttributes
from src.translation.sdt import SDTTranslator


class LoopTranslationMixin:
    """SDT rules for do-while and for loops.

    Put it before SDTTranslator in the class bases so these visit methods win.
    """

    def visit_DoWhileStmt(self, node) -> SynthesizedAttributes:
        start_label = self.labels.new_label()

        result = SynthesizedAttributes()
        result.emit(f"{start_label}:")
        result.extend(self.visit(node.body))
        condition = self.visit(node.condition)
        result.extend(condition)
        result.emit(f"if {self._operand(node.condition, condition)} goto {start_label}")
        return result

    def visit_ForStmt(self, node) -> SynthesizedAttributes:
        test_label = self.labels.new_label()
        body_label = self.labels.new_label() if node.condition is not None else None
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
        result.extend(self.visit(node.body))
        if node.update is not None:
            result.extend(self.visit(node.update))
        result.emit(f"goto {test_label}")
        result.emit(f"{end_label}:")
        result.next_label = end_label
        return result


class LoopTranslator(LoopTranslationMixin, SDTTranslator):
    pass