"""Class information and inheritance lookup."""

from dataclasses import dataclass, field

from src.parser.ast_nodes import ClassDecl, FuncDecl, VarDecl
from src.semantic.errors import (
    CyclicInheritanceError,
    InvalidOverrideError,
    UnknownParentClassError,
)


@dataclass
class ClassInfo:
    name: str
    parent: str | None
    fields: dict = field(default_factory=dict)
    methods: dict = field(default_factory=dict)
    line: int = 1
    column: int | None = None
    parent_line: int | None = None
    parent_column: int | None = None


class ClassTable:
    def __init__(self):
        self.classes = {}

    def register(self, declaration: ClassDecl):
        name = declaration.name.lexeme
        parent = declaration.parent.lexeme if declaration.parent else None

        self.classes[name] = ClassInfo(
            name=name,
            parent=parent,
            fields={
                m.name.lexeme: m for m in declaration.members
                if isinstance(m, VarDecl)
            },
            methods={
                m.name.lexeme: m for m in declaration.members
                if isinstance(m, FuncDecl)
            },
            line=declaration.name.line,
            column=declaration.name.column,
            parent_line=declaration.parent.line if declaration.parent else None,
            parent_column=declaration.parent.column if declaration.parent else None,
        )

    def validate(self, errors: list | None = None):
        """Check parents, cycles and overrides.

        Without `errors` the first problem is raised.  With a list, every
        problem is appended and the table is repaired (a bad parent link is
        dropped) so later lookups can never loop or fail.
        """

        def report(error):
            if errors is None:
                raise error
            errors.append(error)

        for info in self.classes.values():
            if info.parent and info.parent not in self.classes:
                report(UnknownParentClassError(
                    info.parent,
                    info.parent_line or info.line,
                    info.parent_column if info.parent_line else info.column,
                ))
                info.parent = None
                continue

            visited = {info.name}
            parent = info.parent

            while parent:
                if parent in visited:
                    report(CyclicInheritanceError(info.name, info.line, info.column))
                    info.parent = None
                    break
                visited.add(parent)
                parent_info = self.classes.get(parent)
                parent = parent_info.parent if parent_info else None

        for info in self.classes.values():
            if not info.parent:
                continue

            for method_name, method in info.methods.items():
                inherited = self.lookup_method(info.parent, method_name)
                if inherited:
                    parent_method = inherited[1]
                    child_types = tuple(
                        p.param_type.lexeme for p in method.params
                    )
                    parent_types = tuple(
                        p.param_type.lexeme for p in parent_method.params
                    )
                    if (child_types != parent_types or
                            method.return_type.lexeme != parent_method.return_type.lexeme):
                        report(InvalidOverrideError(
                            method_name,
                            method.name.line,
                            method.name.column,
                            class_name=info.name,
                            detail=f"signature differs from '{inherited[0]}.{method_name}'",
                        ))

    def lookup_field(self, class_name, field_name):
        while class_name:
            info = self.classes.get(class_name)
            if info is None:
                return None
            if field_name in info.fields:
                return info.fields[field_name]
            class_name = info.parent
        return None

    def lookup_method(self, class_name, method_name):
        while class_name:
            info = self.classes.get(class_name)
            if info is None:
                return None
            if method_name in info.methods:
                return class_name, info.methods[method_name]
            class_name = info.parent
        return None

    def get_constructor(self, class_name):
        return self.lookup_method(class_name, class_name)

    FIELD_SIZE = 4

    def get_layout(self, class_name: str) -> dict[str, int]:
        """Return ordered {field_name: byte_offset} for class_name,
        including inherited parent fields before child fields."""
        chain = []
        curr = class_name
        while curr:
            info = self.classes[curr]
            chain.append(info)
            curr = info.parent
        chain.reverse()

        layout: dict[str, int] = {}
        offset = 0
        for info in chain:
            for field_name in info.fields:
                if field_name not in layout:
                    layout[field_name] = offset
                    offset += self.FIELD_SIZE
        return layout

    def get_field_offset(self, class_name: str, field_name: str) -> int | None:
        """Return the byte offset of field_name in class_name's layout, or None."""
        layout = self.get_layout(class_name)
        return layout.get(field_name)

    def get_object_size(self, class_name: str) -> int:
        """Return total byte size of an instance of class_name."""
        return len(self.get_layout(class_name)) * self.FIELD_SIZE