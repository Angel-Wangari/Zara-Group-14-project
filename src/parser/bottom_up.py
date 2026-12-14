from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Set, Tuple

from lexer.tokens import Token, TokenType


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


class BottomUpParseError(Exception):
    def __init__(self, message: str, token: Optional[Token] = None):
        self.token = token
        loc = f" at line {token.line}, col {token.column}" if token else ""
        super().__init__(f"{message}{loc}")


def _passthrough(values: List[Any]) -> Any:
    return values[0] if len(values) == 1 else values


def build_zara_rules() -> List[GrammarRule]:
    """Bottom-up BNF grammar for Zara aligned with TokenType names."""
    raw: List[Tuple[str, Tuple[str, ...]]] = [
        ("program", ("decl_list",)),
        ("decl_list", ("decl_list", "decl")),
        ("decl_list", ()),
        ("decl", ("class_decl",)),
        ("decl", ("func_decl",)),
        ("decl", ("var_decl",)),
        ("block", ("LBRACE", "stmt_list", "RBRACE")),
        ("stmt_list", ("stmt_list", "stmt")),
        ("stmt_list", ()),
        ("var_decl", ("primitive_decl",)),
        ("var_decl", ("array_decl",)),
        ("var_decl", ("stack_decl",)),
        ("primitive_decl", ("primitive_type", "IDENTIFIER", "opt_init", "SEMICOLON")),
        ("opt_init", ("ASSIGN", "expr")),
        ("opt_init", ()),
        ("primitive_type", ("INT",)),
        ("primitive_type", ("INTEGER",)),
        ("primitive_type", ("FLOAT",)),
        ("primitive_type", ("STRING",)),
        ("array_decl", ("ARRAY", "IDENTIFIER", "opt_array_size", "SEMICOLON")),
        ("opt_array_size", ("LBRACKET", "INT_LIT", "RBRACKET")),
        ("opt_array_size", ()),
        ("stack_decl", ("STACK", "IDENTIFIER", "SEMICOLON")),
        ("type", ("primitive_type",)),
        ("type", ("ARRAY",)),
        ("type", ("STACK",)),
        ("type", ("IDENTIFIER",)),
        ("return_type", ("type",)),
        ("return_type", ("VOID",)),
        ("stmt", ("var_decl",)),
        ("stmt", ("assign_stmt",)),
        ("stmt", ("expr_stmt",)),
        ("stmt", ("if_stmt",)),
        ("stmt", ("do_while_stmt",)),
        ("stmt", ("for_stmt",)),
        ("stmt", ("return_stmt",)),
        ("stmt", ("block",)),
        ("assign_stmt", ("target", "ASSIGN", "expr", "SEMICOLON")),
        ("expr_stmt", ("expr", "SEMICOLON")),
        ("if_stmt", ("IF", "LPAREN", "expr", "RPAREN", "block", "opt_else")),
        ("opt_else", ("ELSE", "block")),
        ("opt_else", ()),
        ("do_while_stmt", ("DO", "block", "WHILE", "LPAREN", "expr", "RPAREN", "SEMICOLON")),
        ("for_stmt", ("FOR", "LPAREN", "for_init", "opt_expr", "SEMICOLON", "for_update", "RPAREN", "block")),
        ("for_init", ("primitive_decl",)),
        ("for_init", ("assign_stmt",)),
        ("for_init", ("SEMICOLON",)),
        ("opt_expr", ("expr",)),
        ("opt_expr", ()),
        ("for_update", ("target", "ASSIGN", "expr")),
        ("for_update", ()),
        ("return_stmt", ("RETURN", "opt_expr", "SEMICOLON")),
        ("func_kw", ("FUNC",)),
        ("func_kw", ("FUNCTION",)),
        ("func_kw", ("METHOD",)),
        ("func_decl", ("func_kw", "return_type", "IDENTIFIER", "LPAREN", "opt_params", "RPAREN", "block")),
        ("opt_params", ("param_list",)),
        ("opt_params", ()),
        ("param_list", ("param_list", "COMMA", "param")),
        ("param_list", ("param",)),
        ("param", ("type", "IDENTIFIER")),
        ("class_decl", ("CLASS", "IDENTIFIER", "opt_extends", "LBRACE", "class_members", "RBRACE")),
        ("opt_extends", ("EXTENDS", "IDENTIFIER")),
        ("opt_extends", ()),
        ("class_members", ("class_members", "class_member")),
        ("class_members", ()),
        ("class_member", ("var_decl",)),
        ("class_member", ("func_decl",)),
        ("expr", ("target", "ASSIGN", "expr")),
        ("expr", ("equality",)),
        ("target", ("IDENTIFIER",)),
        ("target", ("target", "LBRACKET", "expr", "RBRACKET")),
        ("target", ("target", "DOT", "IDENTIFIER")),
        ("equality", ("equality", "EQUAL_EQUAL", "relational")),
        ("equality", ("relational",)),
        ("relational", ("relational", "GREATER", "additive")),
        ("relational", ("additive",)),
        ("additive", ("additive", "MINUS", "multiplicative")),
        ("additive", ("multiplicative",)),
        ("multiplicative", ("multiplicative", "STAR", "unary")),
        ("multiplicative", ("multiplicative", "SLASH", "unary")),
        ("multiplicative", ("unary",)),
        ("unary", ("MINUS", "unary")),
        ("unary", ("postfix",)),
        ("postfix", ("postfix", "LBRACKET", "expr", "RBRACKET")),
        ("postfix", ("postfix", "DOT", "IDENTIFIER")),
        ("postfix", ("postfix", "LPAREN", "opt_args", "RPAREN")),
        ("postfix", ("primary",)),
        ("opt_args", ("arg_list",)),
        ("opt_args", ()),
        ("arg_list", ("arg_list", "COMMA", "expr")),
        ("arg_list", ("expr",)),
        ("primary", ("INT_LIT",)),
        ("primary", ("FLOAT_LIT",)),
        ("primary", ("STRING_LIT",)),
        ("primary", ("IDENTIFIER",)),
        ("primary", ("obj_creation",)),
        ("primary", ("LPAREN", "expr", "RPAREN")),
        ("obj_creation", ("NEW", "IDENTIFIER", "LPAREN", "opt_args", "RPAREN")),
    ]
    return [GrammarRule(lhs=lhs, rhs=rhs) for lhs, rhs in raw]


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
        Production(index=idx, lhs=r.lhs, rhs=r.rhs, builder=_passthrough)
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

    def __init__(
        self,
        productions: List[Production],
        action_table: Dict[Tuple[int, str], Tuple[str, Any]],
        goto_table: Dict[Tuple[int, str], int],
    ):
        self.productions = productions
        self.action_table = action_table
        self.goto_table = goto_table

    @staticmethod
    def _token_symbol(token: Token) -> str:
        if token.type == TokenType.EOF:
            return "$"
        return token.type.name

    def parse(self, tokens: List[Token]) -> Any:
        state_stack: List[int] = [0]
        value_stack: List[Any] = []
        idx = 0

        while idx < len(tokens):
            token = tokens[idx]
            symbol = self._token_symbol(token)
            state = state_stack[-1]
            action = self.action_table.get((state, symbol))

            if action is None:
                raise BottomUpParseError(
                    f"Unexpected token {token.type.name} ({token.lexeme!r}) in state {state}",
                    token,
                )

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

                ast_val = prod.builder(popped_values)
                goto_state = self.goto_table[(state_stack[-1], prod.lhs)]
                state_stack.append(goto_state)
                value_stack.append(ast_val)
            elif kind == "accept":
                return value_stack[-1] if value_stack else None
            else:
                raise BottomUpParseError(f"Unknown parser action {kind!r}", token)

        raise BottomUpParseError("Unexpected end of token stream")