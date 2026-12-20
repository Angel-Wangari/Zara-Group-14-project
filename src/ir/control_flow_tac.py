"""Control-flow Three-Address Code (TAC) generation.

Week 7 implementation:
1. if / if-else statements using conditional jumps (ifFalse / goto)
2. for and do-while loops using formal TACGenerator helper emitters
3. Integration and cleanup of Week 6 loop translation rules
4. Unique label allocation for arbitrarily nested control structures
"""

from typing import Optional

from src.ir.expression_tac import ExpressionTACMixin
from src.ir.tac_generator import TACGenerator, TACOperand


class ControlFlowTACMixin:
    """TAC rules for if-else, for, and do-while statements.

    Place this before TACGenerator (and ExpressionTACMixin) in the class
    bases so these visitor methods take precedence.
    """

    def visit_IfStmt(self, node) -> Optional[TACOperand]:
        cond = self.visit(node.condition)
        else_block = getattr(node, "else_block", None)

        if else_block is not None:
            else_label = self.new_label()
            end_label = self.new_label()
            self.emit_if_false(cond, else_label)
            self.visit(node.then_block)
            self.emit_goto(end_label)
            self.emit_label(else_label)
            self.visit(else_block)
            self.emit_label(end_label)
        else:
            end_label = self.new_label()
            self.emit_if_false(cond, end_label)
            self.visit(node.then_block)
            self.emit_label(end_label)
        return None

    def visit_ForStmt(self, node) -> Optional[TACOperand]:
        """Translate for (init; condition; update) body into TAC."""
        if getattr(node, "init", None) is not None:
            self.visit(node.init)

        start_label = self.new_label()
        end_label = self.new_label()

        self.emit_label(start_label)
        if getattr(node, "condition", None) is not None:
            cond = self.visit(node.condition)
            self.emit_if_false(cond, end_label)

        self.visit(node.body)

        if getattr(node, "update", None) is not None:
            self.visit(node.update)

        self.emit_goto(start_label)
        self.emit_label(end_label)
        return None

    def visit_DoWhileStmt(self, node) -> Optional[TACOperand]:
        """Translate do body while (condition) into TAC."""
        start_label = self.new_label()

        self.emit_label(start_label)
        self.visit(node.body)

        cond = self.visit(node.condition)
        self.emit_if_true(cond, start_label)
        return None


class ControlFlowTACGenerator(ControlFlowTACMixin, ExpressionTACMixin, TACGenerator):
    """Combined TAC generator with expressions and control flow."""

    pass
