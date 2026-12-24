from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Set, Tuple
from src.lexer.tokens import Token, TokenType
from src.errors.compiler_error import CompilerError, ErrorPhase
from src.parser.ast_nodes import (
    AssignStmt,
    BinaryExpr,
    Block,
    CallExpr,
    ClassDecl,
    DoWhileStmt,
    ExprStmt,
    ForStmt,
    FuncDecl,
    IfStmt,
    IndexExpr,
    LiteralExpr,
    MemberExpr,
    NewExpr,
    Node,
    Param,
    Program,
    ReturnStmt,
    UnaryExpr,
    VarDecl,
    VariableExpr,
)


@dataclass(frozen=True)
class GrammarRule:
    lhs: str
    rhs: Tuple[str, ...]  # empty tuple () represents epsilon


@dataclass(frozen=True)
class Production:
    index: int
    lhs: str
    rhs: Tuple[str, ...]
    builder: Callable[[List[Any]], Any]


@dataclass(frozen=True)
class LRItem:
    rule_idx: int
    dot: int


class BottomUpParseError(CompilerError):
    """Syntax error raised by the bottom-up LR parser."""

    def __init__(self, message: str, token: Optional[Token] = None):
        self.token = token
        line = token.line if token is not None else 0
        column = token.column if token is not None else None
        super().__init__(
            phase=ErrorPhase.SYNTAX,
            message=message,
            line=line,
            column=column,
        )

    def __str__(self) -> str:
        location = f"line {self.line}"
        if self.column is not None:
            location += f", column {self.column}"
        return f"syntax error [{type(self).__name__}] at {location}: {self.message}"


def _passthrough(values: List[Any]) -> Any:
    return values[0] if len(values) == 1 else values


def _build_list(values: List[Any]) -> List[Any]:
    if not values:
        return []
    if len(values) == 1:
        return [values[0]]
    return list(values[0]) + [values[1]]


def _build_comma_list(values: List[Any]) -> List[Any]:
    if not values:
        return []
    if len(values) == 1:
        return [values[0]]
    # (list, COMMA, item)
    return list(values[0]) + [values[2]]


def _build_binary(values: List[Any]) -> BinaryExpr:
    left, op_tok, right = values
    return BinaryExpr(left=left, operator=op_tok, right=right)


def _is_assignable_target(node: Node) -> bool:
    name = type(node).__name__
    if name == "VariableExpr":
        return True
    if name == "Token" and getattr(getattr(node, "type", None), "name", None) == "IDENTIFIER":
        return True
    if name in ("IndexExpr", "MemberExpr"):
        base = node.target if name == "IndexExpr" else node.obj
        return _is_assignable_target(base)
    return False


def _build_assignment(values: List[Any]) -> AssignStmt:
    target, assign_tok, value = values
    if not _is_assignable_target(target):
        raise BottomUpParseError("Invalid assignment target", assign_tok)
    return AssignStmt(target=target, value=value, token=assign_tok)


def _build_unary(values: List[Any]) -> UnaryExpr:
    op_tok, operand = values
    return UnaryExpr(operator=op_tok, operand=operand)


def _build_postfix(values: List[Any]) -> Node:
    if len(values) == 1:
        return values[0]

    base = values[0]
    operator_tok = values[1]

    if operator_tok.type.name == "LBRACKET":
        _, bracket_tok, index_expr, _ = values

        return IndexExpr(
            target=base,
            index=index_expr,
            token=bracket_tok,
        )

    if operator_tok.type.name == "DOT":
        _, _, member_tok = values

        return MemberExpr(
            obj=base,
            member=member_tok,
        )

    if operator_tok.type.name == "LPAREN":
        _, lparen_tok, args, _ = values

        return CallExpr(
            callee=base,
            arguments=args or [],
            token=lparen_tok,
        )

    raise ValueError(f"Unsupported postfix operator: {operator_tok.type}")

def _build_primary(values: List[Any]) -> Node:
    if len(values) == 3:
        # (LPAREN, expr, RPAREN)
        return values[1]
    tok = values[0]
    if isinstance(tok, Node):
        return tok
    if tok.type == TokenType.INT_LIT:
        return LiteralExpr(value=int(tok.lexeme), token=tok)
    if tok.type == TokenType.FLOAT_LIT:
        return LiteralExpr(value=float(tok.lexeme), token=tok)
    if tok.type == TokenType.STRING_LIT:
        return LiteralExpr(value=tok.lexeme[1:-1], token=tok)
    if tok.type == TokenType.IDENTIFIER:
        return VariableExpr(name=tok.lexeme, token=tok)
    return tok


def _build_obj_creation(values: List[Any]) -> NewExpr:
    # (NEW, IDENTIFIER, LPAREN, opt_args, RPAREN)
    _, class_tok, _, args, _ = values
    return NewExpr(class_name=class_tok, arguments=args or [])


def _build_primitive_decl(values: List[Any]) -> VarDecl:
    # (primitive_type, IDENTIFIER, opt_init, SEMICOLON)
    prim_type_tok, name_tok, initializer, _ = values
    return VarDecl(var_type=prim_type_tok, name=name_tok, initializer=initializer)


def _build_array_decl(values: List[Any]) -> VarDecl:
    # (ARRAY, IDENTIFIER, opt_array_size, SEMICOLON)
    array_tok, name_tok, array_size, _ = values
    return VarDecl(var_type=array_tok, name=name_tok, array_size=array_size)


def _build_stack_decl(values: List[Any]) -> VarDecl:
    # (STACK, IDENTIFIER, SEMICOLON)
    stack_tok, name_tok, _ = values
    return VarDecl(var_type=stack_tok, name=name_tok)


def _build_assign_stmt(values: List[Any]) -> AssignStmt:
    # (postfix, ASSIGN, expr, SEMICOLON)
    return _build_assignment(values[:3])


def _build_expr_stmt(values: List[Any]) -> ExprStmt:
    # (expr, SEMICOLON)
    return ExprStmt(expression=values[0])


def _build_if_stmt(values: List[Any]) -> IfStmt:
    # (IF, LPAREN, expr, RPAREN, block, opt_else)
    if_tok, _, cond, _, then_block, else_block = values
    return IfStmt(condition=cond, then_block=then_block, else_block=else_block, token=if_tok)


def _build_do_while_stmt(values: List[Any]) -> DoWhileStmt:
    # (DO, block, WHILE, LPAREN, expr, RPAREN, SEMICOLON)
    do_tok, body_block, _, _, cond, _, _ = values
    return DoWhileStmt(body=body_block, condition=cond, token=do_tok)


def _build_for_stmt(values: List[Any]) -> ForStmt:
    # (FOR, LPAREN, for_init, opt_expr, SEMICOLON, for_update, RPAREN, block)
    for_tok, _, init_node, cond_node, _, update_node, _, body_block = values
    return ForStmt(
        init=init_node,
        condition=cond_node,
        update=update_node,
        body=body_block,
        token=for_tok,
    )


def _build_return_stmt(values: List[Any]) -> ReturnStmt:
    # (RETURN, opt_expr, SEMICOLON)
    ret_tok, val_expr, _ = values
    return ReturnStmt(value=val_expr, token=ret_tok)


def _build_func_decl(values: List[Any]) -> FuncDecl:
    # (func_kw, return_type, IDENTIFIER, LPAREN, opt_params, RPAREN, block)
    _, ret_type_tok, name_tok, _, params, _, body_block = values
    return FuncDecl(
        return_type=ret_type_tok,
        name=name_tok,
        params=params or [],
        body=body_block,
    )


def _build_param(values: List[Any]) -> Param:
    # (type, IDENTIFIER)
    param_type_tok, name_tok = values
    return Param(param_type=param_type_tok, name=name_tok)


def _build_class_decl(values: List[Any]) -> ClassDecl:
    # (CLASS, IDENTIFIER, opt_extends, LBRACE, class_members, RBRACE)
    _, name_tok, parent_tok, _, members, _ = values

    return ClassDecl(
        name=name_tok,
        parent=parent_tok,
        members=members or [],
    )


_BUILDERS: Dict[Tuple[str, Tuple[str, ...]], Callable[[List[Any]], Any]] = {
    ("program", ("decl_list",)): lambda v: Program(declarations=v[0] or []),
    ("decl_list", ("decl_list", "decl")): _build_list,
    ("decl_list", ()): lambda v: [],
    ("decl", ("class_decl",)): _passthrough,
    ("decl", ("func_decl",)): _passthrough,
    ("decl", ("var_decl",)): _passthrough,
    ("block", ("LBRACE", "stmt_list", "RBRACE")): lambda v: Block(statements=v[1] or []),
    ("stmt_list", ("stmt_list", "stmt")): _build_list,
    ("stmt_list", ()): lambda v: [],
    ("var_decl", ("primitive_decl",)): _passthrough,
    ("var_decl", ("array_decl",)): _passthrough,
    ("var_decl", ("stack_decl",)): _passthrough,
    ("var_decl", ("object_decl",)): _passthrough,
    ("object_decl", ("IDENTIFIER", "IDENTIFIER", "opt_init", "SEMICOLON")): _build_primitive_decl,
    ("primitive_decl", ("primitive_type", "IDENTIFIER", "opt_init", "SEMICOLON")): _build_primitive_decl,
    ("opt_init", ("ASSIGN", "expr")): lambda v: v[1],
    ("opt_init", ()): lambda v: None,
    ("primitive_type", ("INT",)): _passthrough,
    ("primitive_type", ("INTEGER",)): _passthrough,
    ("primitive_type", ("FLOAT",)): _passthrough,
    ("primitive_type", ("STRING",)): _passthrough,
    ("array_decl", ("ARRAY", "IDENTIFIER", "opt_array_size", "SEMICOLON")): _build_array_decl,
    ("opt_array_size", ("LBRACKET", "INT_LIT", "RBRACKET")): lambda v: LiteralExpr(value=int(v[1].lexeme), token=v[1]),
    ("opt_array_size", ()): lambda v: None,
    ("stack_decl", ("STACK", "IDENTIFIER", "SEMICOLON")): _build_stack_decl,
    ("type", ("primitive_type",)): _passthrough,
    ("type", ("ARRAY",)): _passthrough,
    ("type", ("STACK",)): _passthrough,
    ("type", ("IDENTIFIER",)): _passthrough,
    ("return_type", ("type",)): _passthrough,
    ("return_type", ("VOID",)): _passthrough,
    ("stmt", ("var_decl",)): _passthrough,
    ("stmt", ("assign_stmt",)): _passthrough,
    ("stmt", ("expr_stmt",)): _passthrough,
    ("stmt", ("if_stmt",)): _passthrough,
    ("stmt", ("do_while_stmt",)): _passthrough,
    ("stmt", ("for_stmt",)): _passthrough,
    ("stmt", ("return_stmt",)): _passthrough,
    ("stmt", ("block",)): _passthrough,
    ("assign_stmt", ("postfix", "ASSIGN", "expr", "SEMICOLON")): _build_assign_stmt,
    ("expr_stmt", ("expr", "SEMICOLON")): _build_expr_stmt,
    ("if_stmt", ("IF", "LPAREN", "expr", "RPAREN", "block", "opt_else")): _build_if_stmt,
    ("opt_else", ("ELSE", "block")): lambda v: v[1],
    ("opt_else", ()): lambda v: None,
    ("do_while_stmt", ("DO", "block", "WHILE", "LPAREN", "expr", "RPAREN", "SEMICOLON")): _build_do_while_stmt,
    ("for_stmt", ("FOR", "LPAREN", "for_init", "opt_expr", "SEMICOLON", "for_update", "RPAREN", "block")): _build_for_stmt,
    ("for_init", ("primitive_decl",)): _passthrough,
    ("for_init", ("assign_stmt",)): _passthrough,
    ("for_init", ("SEMICOLON",)): lambda v: None,
    ("opt_expr", ("expr",)): _passthrough,
    ("opt_expr", ()): lambda v: None,
    ("for_update", ("postfix", "ASSIGN", "expr")): _build_assignment,
    ("for_update", ()): lambda v: None,
    ("return_stmt", ("RETURN", "opt_expr", "SEMICOLON")): _build_return_stmt,
    ("func_kw", ("FUNC",)): _passthrough,
    ("func_decl", ("func_kw", "return_type", "IDENTIFIER", "LPAREN", "opt_params", "RPAREN", "block")): _build_func_decl,
    ("opt_params", ("param_list",)): _passthrough,
    ("opt_params", ()): lambda v: [],
    ("param_list", ("param_list", "COMMA", "param")): _build_comma_list,
    ("param_list", ("param",)): lambda v: [v[0]],
    ("param", ("type", "IDENTIFIER")): _build_param,
    ("class_decl", ("CLASS", "IDENTIFIER", "opt_extends", "LBRACE", "class_members", "RBRACE")): _build_class_decl,
    ("opt_extends", ("EXTENDS", "IDENTIFIER")): lambda v: v[1],
    ("opt_extends", ()): lambda v: None,
    ("class_members", ("class_members", "class_member")): _build_list,
    ("class_members", ()): lambda v: [],
    ("class_member", ("var_decl",)): _passthrough,
    ("class_member", ("func_decl",)): _passthrough,
    ("expr", ("postfix", "ASSIGN", "expr")): _build_assignment,
    ("expr", ("equality",)): _passthrough,
    ("equality", ("equality", "EQUAL_EQUAL", "relational")): _build_binary,
    ("equality", ("relational",)): _passthrough,
    ("relational", ("relational", "GREATER", "additive")): _build_binary,
    ("relational", ("additive",)): _passthrough,
    ("additive", ("additive", "MINUS", "multiplicative")): _build_binary,
    ("additive", ("multiplicative",)): _passthrough,
    ("multiplicative", ("multiplicative", "STAR", "unary")): _build_binary,
    ("multiplicative", ("multiplicative", "SLASH", "unary")): _build_binary,
    ("multiplicative", ("unary",)): _passthrough,
    ("unary", ("MINUS", "unary")): _build_unary,
    ("unary", ("postfix",)): _passthrough,
    ("postfix", ("postfix", "LBRACKET", "expr", "RBRACKET")): _build_postfix,
    ("postfix", ("postfix", "DOT", "IDENTIFIER")): _build_postfix,
    ("postfix", ("postfix", "LPAREN", "opt_args", "RPAREN")): _build_postfix,
    ("postfix", ("primary",)): _passthrough,
    ("opt_args", ("arg_list",)): _passthrough,
    ("opt_args", ()): lambda v: [],
    ("arg_list", ("arg_list", "COMMA", "expr")): _build_comma_list,
    ("arg_list", ("expr",)): lambda v: [v[0]],
    ("primary", ("INT_LIT",)): _build_primary,
    ("primary", ("FLOAT_LIT",)): _build_primary,
    ("primary", ("STRING_LIT",)): _build_primary,
    ("primary", ("IDENTIFIER",)): _build_primary,
    ("primary", ("obj_creation",)): _build_primary,
    ("primary", ("LPAREN", "expr", "RPAREN")): _build_primary,
    ("obj_creation", ("NEW", "IDENTIFIER", "LPAREN", "opt_args", "RPAREN")): _build_obj_creation,
}


def build_zara_rules() -> List[GrammarRule]:
    """Bottom-up BNF grammar for Zara aligned with TokenType names."""
    return [GrammarRule(lhs=lhs, rhs=rhs) for lhs, rhs in _BUILDERS.keys()]


def compute_first_and_follow(
    rules: List[GrammarRule], start_symbol: str, nonterminals: Set[str]
) -> Tuple[Dict[str, Set[str]], Dict[str, Set[str]]]:
    first: Dict[str, Set[str]] = defaultdict(set)
    follow: Dict[str, Set[str]] = defaultdict(set)
    follow[start_symbol].add("$")

    changed = True
    while changed:
        changed = False
        for rule in rules:
            lhs = rule.lhs
            rhs = rule.rhs
            if not rhs:
                if "ε" not in first[lhs]:
                    first[lhs].add("ε")
                    changed = True
                continue

            nullable_prefix = True
            for sym in rhs:
                if sym not in nonterminals:
                    if sym not in first[lhs]:
                        first[lhs].add(sym)
                        changed = True
                    nullable_prefix = False
                    break
                for f in first[sym] - {"ε"}:
                    if f not in first[lhs]:
                        first[lhs].add(f)
                        changed = True
                if "ε" not in first[sym]:
                    nullable_prefix = False
                    break
            if nullable_prefix and "ε" not in first[lhs]:
                first[lhs].add("ε")
                changed = True

    changed = True
    while changed:
        changed = False
        for rule in rules:
            lhs = rule.lhs
            rhs = rule.rhs
            for i, sym in enumerate(rhs):
                if sym not in nonterminals:
                    continue
                trailer_nullable = True
                for nxt in rhs[i + 1 :]:
                    if nxt not in nonterminals:
                        if nxt not in follow[sym]:
                            follow[sym].add(nxt)
                            changed = True
                        trailer_nullable = False
                        break
                    for f in first[nxt] - {"ε"}:
                        if f not in follow[sym]:
                            follow[sym].add(f)
                            changed = True
                    if "ε" not in first[nxt]:
                        trailer_nullable = False
                        break
                if trailer_nullable:
                    for f in follow[lhs]:
                        if f not in follow[sym]:
                            follow[sym].add(f)
                            changed = True

    return first, follow


def generate_slr_tables(
    rules: List[GrammarRule], start_symbol: str = "program"
) -> Tuple[
    List[Production],
    Dict[Tuple[int, str], Tuple[str, Any]],
    Dict[Tuple[int, str], int],
    List[Tuple[int, str, Tuple[str, Any], Tuple[str, Any]]],
]:
    aug_start = f"{start_symbol}'"
    augmented_rules = [GrammarRule(lhs=aug_start, rhs=(start_symbol,))] + list(rules)
    nonterminals: Set[str] = {aug_start} | {r.lhs for r in augmented_rules}

    _, follow = compute_first_and_follow(augmented_rules, aug_start, nonterminals)

    rules_by_lhs: Dict[str, List[int]] = defaultdict(list)
    for idx, rule in enumerate(augmented_rules):
        rules_by_lhs[rule.lhs].append(idx)

    def closure(items: Set[LRItem]) -> Set[LRItem]:
        acc = set(items)
        added = True
        while added:
            added = False
            for item in list(acc):
                rule = augmented_rules[item.rule_idx]
                if item.dot < len(rule.rhs):
                    sym = rule.rhs[item.dot]
                    if sym in nonterminals:
                        for r_idx in rules_by_lhs[sym]:
                            new_item = LRItem(rule_idx=r_idx, dot=0)
                            if new_item not in acc:
                                acc.add(new_item)
                                added = True
        return acc

    def goto(items: Set[LRItem], symbol: str) -> Set[LRItem]:
        moved: Set[LRItem] = set()
        for item in items:
            rule = augmented_rules[item.rule_idx]
            if item.dot < len(rule.rhs) and rule.rhs[item.dot] == symbol:
                moved.add(LRItem(rule_idx=item.rule_idx, dot=item.dot + 1))
        return closure(moved) if moved else set()

    start_state = closure({LRItem(rule_idx=0, dot=0)})
    states: List[Set[LRItem]] = [start_state]
    state_to_id: Dict[FrozenSet[LRItem], int] = {frozenset(start_state): 0}
    transitions: Dict[Tuple[int, str], int] = {}

    queue = [0]
    while queue:
        state_id = queue.pop(0)
        current_items = states[state_id]
        symbols_after_dot: Set[str] = set()
        for item in current_items:
            rule = augmented_rules[item.rule_idx]
            if item.dot < len(rule.rhs):
                symbols_after_dot.add(rule.rhs[item.dot])

        for sym in sorted(symbols_after_dot):
            nxt = goto(current_items, sym)
            if not nxt:
                continue
            frozen = frozenset(nxt)
            if frozen not in state_to_id:
                new_id = len(states)
                state_to_id[frozen] = new_id
                states.append(nxt)
                queue.append(new_id)
            transitions[(state_id, sym)] = state_to_id[frozen]

    productions: List[Production] = [
        Production(
            index=idx,
            lhs=r.lhs,
            rhs=r.rhs,
            builder=_passthrough if idx == 0 else _BUILDERS[(r.lhs, r.rhs)],
        )
        for idx, r in enumerate(augmented_rules)
    ]

    action_table: Dict[Tuple[int, str], Tuple[str, Any]] = {}
    goto_table: Dict[Tuple[int, str], int] = {}
    conflicts: List[Tuple[int, str, Tuple[str, Any], Tuple[str, Any]]] = []

    def set_action(state_id: int, sym: str, new_act: Tuple[str, Any]) -> None:
        key = (state_id, sym)
        existing = action_table.get(key)
        if existing is None:
            action_table[key] = new_act
        elif existing != new_act:
            conflicts.append((state_id, sym, existing, new_act))
            if {existing[0], new_act[0]} == {"shift", "reduce"}:
                action_table[key] = (
                    existing if existing[0] == "shift" else new_act
                )

    for (state_id, sym), target_id in transitions.items():
        if sym in nonterminals:
            goto_table[(state_id, sym)] = target_id
        else:
            set_action(state_id, sym, ("shift", target_id))

    for state_id, item_set in enumerate(states):
        for item in item_set:
            rule = augmented_rules[item.rule_idx]
            if item.dot == len(rule.rhs):
                if rule.lhs == aug_start:
                    set_action(state_id, "$", ("accept", None))
                else:
                    for lookahead in follow[rule.lhs]:
                        set_action(state_id, lookahead, ("reduce", item.rule_idx))

    return productions, action_table, goto_table, conflicts


class LRParser:
    """Bottom-up LR parser driven by ACTION and GOTO tables."""

    SYNC_TOKENS = {
        TokenType.SEMICOLON,
        TokenType.RBRACE,
        TokenType.EOF,
        TokenType.INT,
        TokenType.INTEGER,
        TokenType.FLOAT,
        TokenType.STRING,
        TokenType.ARRAY,
        TokenType.STACK,
        TokenType.IF,
        TokenType.FOR,
        TokenType.DO,
        TokenType.RETURN,
        TokenType.FUNC,
        TokenType.CLASS,
    }

    def __init__(
        self,
        productions: List[Production],
        action_table: Dict[Tuple[int, str], Tuple[str, Any]],
        goto_table: Dict[Tuple[int, str], int],
        reporter=None,
    ):
        self.productions = productions
        self.action_table = action_table
        self.goto_table = goto_table
        self.reporter = reporter
        self.errors: List[BottomUpParseError] = []

    def _record_error(self, error: BottomUpParseError) -> None:
        """Record a syntax error locally and in the shared ErrorReporter."""
        self.errors.append(error)
        if self.reporter is not None:
            self.reporter.add_error(error)

    @staticmethod
    def _token_symbol(token: Token) -> str:
        if token.type == TokenType.EOF:
            return "$"
        return token.type.name

    def _recover_from_error(
        self,
        tokens: List[Token],
        idx: int,
        state_stack: List[int],
        value_stack: List[Any],
    ) -> int:
        """Panic-mode error recovery: skip to a synchronizing token and unwind stacks."""
        # Advance past the offending token if it's not EOF
        if idx < len(tokens) and tokens[idx].type != TokenType.EOF:
            idx += 1

        while idx < len(tokens):
            # Skip until a synchronizing token (`;`, `}`, statement keyword, or EOF)
            while idx < len(tokens) and tokens[idx].type not in self.SYNC_TOKENS:
                idx += 1

            if idx >= len(tokens):
                return idx

            # Consume trailing semicolon so parsing resumes at the next statement
            if tokens[idx].type == TokenType.SEMICOLON:
                idx += 1
                if idx >= len(tokens):
                    return idx

            if tokens[idx].type == TokenType.EOF:
                return idx

            next_symbol = self._token_symbol(tokens[idx])

            # Try unwinding a copy first so we only discard states if a valid
            # recovery point exists for next_symbol.
            saved_states = list(state_stack)
            saved_values = list(value_stack)
            while (
                len(saved_states) > 1
                and (saved_states[-1], next_symbol) not in self.action_table
            ):
                saved_states.pop()
                if saved_values:
                    saved_values.pop()

            if (saved_states[-1], next_symbol) in self.action_table:
                state_stack[:] = saved_states
                value_stack[:] = saved_values
                return idx

            # No state accepts this sync token; skip it and keep searching.
            idx += 1

        return idx

    def parse_with_recovery(self, tokens: List[Token]) -> Tuple[Any, List[BottomUpParseError]]:
        """Parse tokens with panic-mode error recovery, returning (ast, errors)."""
        ast = self.parse(tokens, recover=True)
        return ast, list(self.errors)

    def parse(self, tokens: List[Token], recover: bool = False) -> Any:
        self.errors = []
        if not tokens:
            if recover:
                return None
            err = BottomUpParseError("Unexpected end of token stream")
            self._record_error(err)
            raise err

        state_stack: List[int] = [0]
        value_stack: List[Any] = []
        idx = 0

        while idx < len(tokens):
            token = tokens[idx]
            symbol = self._token_symbol(token)
            state = state_stack[-1]
            action = self.action_table.get((state, symbol))

            if action is None:
                err = BottomUpParseError(
                    f"Unexpected token {token.type.name} ({token.lexeme!r}) in state {state}",
                    token,
                )
                self._record_error(err)
                if not recover:
                    raise err
                if token.type == TokenType.EOF:
                    break
                prev_idx = idx
                idx = self._recover_from_error(tokens, idx, state_stack, value_stack)
                if idx == prev_idx:
                    idx += 1
                continue

            kind, payload = action

            if kind == "shift":
                state_stack.append(payload)
                value_stack.append(token)
                idx += 1
            elif kind == "reduce":
                prod = self.productions[payload]
                pop_count = len(prod.rhs)
                popped_values = value_stack[-pop_count:] if pop_count else []
                if pop_count:
                    del state_stack[-pop_count:]
                    del value_stack[-pop_count:]
                if not state_stack:
                    state_stack.append(0)

                try:
                    ast_val = prod.builder(popped_values)
                except BottomUpParseError as err:
                    self._record_error(err)
                    if not recover:
                        raise
                    ast_val = None
                except (AttributeError, IndexError, TypeError, ValueError) as exc:
                    err = BottomUpParseError(
                        f"Malformed syntax while reducing {prod.lhs}: {exc}", token
                    )
                    self._record_error(err)
                    if not recover:
                        raise err
                    ast_val = None

                goto_state = self.goto_table.get((state_stack[-1], prod.lhs))
                if goto_state is None:
                    err = BottomUpParseError(
                        f"Unable to recover after reducing {prod.lhs} at token {token.type.name} ({token.lexeme!r})",
                        token,
                    )
                    self._record_error(err)
                    if not recover:
                        raise err
                    if token.type == TokenType.EOF:
                        break
                    prev_idx = idx
                    idx = self._recover_from_error(tokens, idx, state_stack, value_stack)
                    if idx == prev_idx:
                        idx += 1
                    continue

                state_stack.append(goto_state)
                value_stack.append(ast_val)
            elif kind == "accept":
                return value_stack[-1] if value_stack else None
            else:
                err = BottomUpParseError(f"Unknown parser action {kind!r}", token)
                self._record_error(err)
                if not recover:
                    raise err
                idx += 1

        if recover:
            return value_stack[-1] if value_stack else None
        err = BottomUpParseError("Unexpected end of token stream")
        self._record_error(err)
        raise err
