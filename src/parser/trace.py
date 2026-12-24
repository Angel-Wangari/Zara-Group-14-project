# Step-by-step stack trace for the bottom-up (LR) parser - Melisa (Week 4)

from typing import List

from src.parser.bottom_up import BottomUpParseError, LRParser

LOOKAHEAD_SHOWN = 4


class TracingLRParser(LRParser):
    """LRParser that records the stack, remaining input and action at every step."""

    def __init__(self, productions, action_table, goto_table, reporter=None):
        super().__init__(productions, action_table, goto_table, reporter=reporter)
        self.rows: List[tuple] = []

    def _log(self, step, states, symbols, tokens, idx, action):
        stack = str(states[0])
        for symbol, state in zip(symbols, states[1:]):
            stack += f" {symbol} {state}"
        ahead = [self._token_symbol(t) for t in tokens[idx:idx + LOOKAHEAD_SHOWN]]
        more = " ..." if idx + LOOKAHEAD_SHOWN < len(tokens) else ""
        self.rows.append((str(step), stack, " ".join(ahead) + more, action))

    def parse(self, tokens, recover=False):
        self.errors = []
        self.rows = []
        if not tokens:
            if recover:
                return None
            err = BottomUpParseError("Unexpected end of token stream")
            self._record_error(err)
            raise err

        states, values, symbols = [0], [], []
        idx, step = 0, 1

        while idx < len(tokens):
            token = tokens[idx]
            symbol = self._token_symbol(token)
            action = self.action_table.get((states[-1], symbol))

            if action is None:
                self._log(step, states, symbols, tokens, idx, f"ERROR on {symbol}")
                err = BottomUpParseError(
                    f"Unexpected token {token.type.name} ({token.lexeme!r}) in state {states[-1]}",
                    token,
                )
                self._record_error(err)
                if not recover:
                    raise err
                if token.type.name == "EOF":
                    break
                prev_idx = idx
                idx = self._recover_from_error(tokens, idx, states, values)
                symbols = symbols[:len(values)]
                if idx == prev_idx:
                    idx += 1
                self._log(step, states, symbols, tokens, idx, "recover")
                step += 1
                continue

            kind, payload = action
            if kind == "shift":
                self._log(step, states, symbols, tokens, idx, f"shift {symbol}, go to state {payload}")
                states.append(payload)
                values.append(token)
                symbols.append(symbol)
                idx += 1
            elif kind == "reduce":
                prod = self.productions[payload]
                rhs = " ".join(prod.rhs) or "(empty)"
                self._log(step, states, symbols, tokens, idx, f"reduce {prod.lhs} -> {rhs}")
                count = len(prod.rhs)
                popped = values[-count:] if count else []
                if count:
                    del states[-count:]
                    del values[-count:]
                    del symbols[-count:]
                if not states:
                    states.append(0)
                try:
                    node = prod.builder(popped)
                except BottomUpParseError as err:
                    self._record_error(err)
                    if not recover:
                        raise
                    node = None
                except (AttributeError, IndexError, TypeError, ValueError) as exc:
                    err = BottomUpParseError(
                        f"Malformed syntax while reducing {prod.lhs}: {exc}", token
                    )
                    self._record_error(err)
                    if not recover:
                        raise err
                    node = None
                goto_state = self.goto_table.get((states[-1], prod.lhs))
                if goto_state is None:
                    err = BottomUpParseError(
                        f"Unable to recover after reducing {prod.lhs} at token {token.type.name} ({token.lexeme!r})",
                        token,
                    )
                    self._record_error(err)
                    if not recover:
                        raise err
                    if token.type.name == "EOF":
                        break
                    prev_idx = idx
                    idx = self._recover_from_error(tokens, idx, states, values)
                    symbols = symbols[:len(values)]
                    if idx == prev_idx:
                        idx += 1
                    step += 1
                    continue
                states.append(goto_state)
                values.append(node)
                symbols.append(prod.lhs)
            elif kind == "accept":
                self._log(step, states, symbols, tokens, idx, "accept")
                return values[-1] if values else None
            step += 1

        if recover:
            return values[-1] if values else None
        err = BottomUpParseError("Unexpected end of token stream")
        self._record_error(err)
        raise err

    def format_trace(self) -> str:
        header = ("STEP", "STACK", "INPUT", "ACTION")
        rows = [header] + self.rows
        widths = [max(len(row[i]) for row in rows) for i in range(3)]
        lines = [
            f"{row[0]:>{widths[0]}}  {row[1]:<{widths[1]}}  {row[2]:<{widths[2]}}  {row[3]}"
            for row in rows
        ]
        return "\n".join(lines)