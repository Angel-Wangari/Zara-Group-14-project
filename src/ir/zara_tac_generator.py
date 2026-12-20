"""Integrated Zara TAC generator used by the compiler pipeline.

Combines the team's expression/assignment and control-flow visitors with the
base generator's function, call, return, class and method handling.
"""

from parser.ast_nodes import NewExpr
from src.ir.control_flow_tac import ControlFlowTACMixin
from src.ir.expression_tac import ExpressionTACMixin
from src.ir.tac_generator import OperandKind, TACGenerator, TACOp, TACOperand


class ZaraTACGenerator(ControlFlowTACMixin, ExpressionTACMixin, TACGenerator):
    """Complete TAC visitor assembled from the Week 7 implementation modules."""

    def visit_UnaryExpr(self, node):
        # ExpressionTACMixin handles arithmetic negation. Preserve the base
        # generator's logical NOT support as well.
        if node.operator.lexeme == "!":
            return TACGenerator.visit_UnaryExpr(self, node)
        return ExpressionTACMixin.visit_UnaryExpr(self, node)

    def visit_NewExpr(self, node):
        """Emit object allocation for a Zara ``new ClassName(...)`` expression."""
        destination = self.new_temp()
        class_name = node.class_name.lexeme
        self.emit(TACOp.NEW, result=destination,
                  arg1=TACOperand(OperandKind.TYPE, class_name))
        return destination
