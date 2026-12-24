from typing import List

from src.parser.ast_nodes import ClassDecl
from src.oop.class_table import ClassTable


def build_class_table(ast) -> ClassTable:
    table = ClassTable()
    for declaration in getattr(ast, "declarations", []):
        if isinstance(declaration, ClassDecl):
            table.register(declaration)
    return table


def _chain(table: ClassTable, name: str) -> List[str]:
    chain: List[str] = []
    while name is not None and name in table.classes and name not in chain:
        chain.append(name)
        name = table.classes[name].parent
    chain.reverse()
    return chain


def format_hierarchy(table: ClassTable) -> str:
    children = {}
    roots = []
    for name, info in table.classes.items():
        if info.parent in table.classes:
            children.setdefault(info.parent, []).append(name)
        else:
            roots.append(name)

    lines = ["Class hierarchy:"]

    def walk(name: str, depth: int) -> None:
        lines.append("  " * (depth + 1) + name)
        for child in children.get(name, []):
            walk(child, depth + 1)

    for root in roots:
        walk(root, 0)
    return "\n".join(lines)


def format_class(table: ClassTable, name: str) -> str:
    info = table.classes[name]
    chain = _chain(table, name)
    header = f"Class {name}" + (f" extends {info.parent}" if info.parent else "")
    lines = [f"{header}   (object size: {table.get_object_size(name)} bytes)"]

    lines.append("  fields:")
    layout = table.get_layout(name)
    if not layout:
        lines.append("    (none)")
    for field_name, offset in layout.items():
        owner = next(c for c in chain if field_name in table.classes[c].fields)
        origin = f"  inherited from {owner}" if owner != name else ""
        lines.append(f"    {field_name:<14} offset {offset:<4}{origin}".rstrip())

    lines.append("  methods:")
    method_names = sorted({m for c in chain for m in table.classes[c].methods})
    if not method_names:
        lines.append("    (none)")
    for method_name in method_names:
        owner, _ = table.lookup_method(name, method_name)
        note = ""
        if owner != name:
            note = "  inherited"
        elif info.parent in table.classes and table.lookup_method(info.parent, method_name):
            note = f"  overrides {table.lookup_method(info.parent, method_name)[0]}.{method_name}"
        target = f"{owner}.{method_name}"
        lines.append(f"    {method_name:<14} -> {target:<24}{note}".rstrip())
    return "\n".join(lines)


def format_class_report(table: ClassTable) -> str:
    if not table.classes:
        return "(no classes declared)"
    sections = [format_hierarchy(table)]
    sections.extend(format_class(table, name) for name in table.classes)
    return "\n\n".join(sections)