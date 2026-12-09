from symbol import Symbol


def print_symbol_table(table, title: str = "ZARA SYMBOL TABLE") -> None:
    """Print a clean, aligned table showing all symbols and their current state."""
    symbols = table.get_all() if hasattr(table, "get_all") else list(table._table.values())

    headers = ["Name", "Kind", "Type", "Value", "Scope", "Line"]
    rows = []

    for sym in symbols:
        if not isinstance(sym, Symbol):
            continue
        kind_str = sym.kind.value if hasattr(sym.kind, "value") else str(sym.kind)
        type_str = sym.type_label() if hasattr(sym, "type_label") else str(sym.data_type)
        val_str = repr(sym.value)
        scope_str = str(sym.scope)
        line_str = "-" if sym.line is None else str(sym.line)
        rows.append([sym.name, kind_str, type_str, val_str, scope_str, line_str])

    col_widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            if len(cell) > col_widths[i]:
                col_widths[i] = len(cell)

    def format_line(values: list[str]) -> str:
        return "| " + " | ".join(val.ljust(col_widths[i]) for i, val in enumerate(values)) + " |"

    border = "+-" + "-+-".join("-" * w for w in col_widths) + "-+"

    print(f"\n=== {title} (Total: {len(rows)}) ===")
    if not rows:
        print("(Symbol table is empty)")
        return

    print(border)
    print(format_line(headers))
    print(border)
    for row in rows:
        print(format_line(row))
    print(border)
