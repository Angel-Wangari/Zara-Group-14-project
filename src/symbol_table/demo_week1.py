from symbol import DataType, Kind, Symbol
from symbol_table import SymbolTable, SymbolTableError
from display import print_symbol_table


def run_demo() -> None:
    st = SymbolTable()

    # 1. Add symbols covering Integer, Float, String, Array, Stack, and subprograms
    st.insert(Symbol(name="maxRetries", kind=Kind.VARIABLE, data_type=DataType.INTEGER, value=3, scope="global", line=1))
    st.insert(Symbol(name="taxRate", kind=Kind.VARIABLE, data_type=DataType.FLOAT, value=0.16, scope="global", line=2))
    st.insert(Symbol(name="campusName", kind=Kind.VARIABLE, data_type=DataType.STRING, value="DeKUT", scope="global", line=3))
    st.insert(
        Symbol(
            name="scores",
            kind=Kind.VARIABLE,
            data_type=DataType.ARRAY,
            element_type=DataType.INTEGER,
            size=5,
            value=[85, 92, 78, 88, 95],
            scope="global",
            line=4,
        )
    )
    st.insert(Symbol(name="callHistory", kind=Kind.VARIABLE, data_type=DataType.STACK, element_type=DataType.STRING, scope="global", line=5))
    st.insert(Symbol(name="computeTotal", kind=Kind.FUNCTION, data_type=DataType.FLOAT, scope="global", line=7))
    st.insert(Symbol(name="recordEvent", kind=Kind.FUNCTION, data_type=DataType.STRING, scope="global", line=13))

    print_symbol_table(st, "INITIAL SYMBOL TABLE")

    # 2. Search and retrieve symbols
    print(f"\nSearch 'campusName' -> {st.contains('campusName')}")
    print(f"Search 'unknownSym' -> {st.contains('unknownSym')}")
    sym = st.lookup("scores")
    print(f"Retrieved '{sym.name}' -> type={sym.type_label()}, value={sym.value}, line={sym.line}")

    # 3. Update existing symbols
    st.update("maxRetries", 5)
    st.update("taxRate", 0.18)
    st.update("campusName", "Dedan Kimathi")
    st.update("callHistory", "login_ok")
    print_symbol_table(st, "AFTER SYMBOL UPDATES")

    # 4. Verify error handling on invalid operations
    invalid_checks = [
        ("Duplicate insert", lambda: st.insert(Symbol(name="maxRetries", kind=Kind.VARIABLE, data_type=DataType.INTEGER, value=2, line=20))),
        ("Reserved word insert", lambda: st.insert(Symbol(name="while", kind=Kind.VARIABLE, data_type=DataType.INTEGER, value=1, line=21))),
        ("Undeclared lookup", lambda: st.lookup("unregisteredVar")),
        ("Type mismatch update", lambda: st.update("maxRetries", "wrong_type")),
    ]

    print("\n=== INVALID OPERATION CHECKS ===")
    for label, fn in invalid_checks:
        try:
            fn()
        except SymbolTableError as exc:
            print(f"[PASS] {label}: {exc}")


if __name__ == "__main__":
    run_demo()
