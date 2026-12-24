
"""Class information and inheritance lookup."""

from dataclasses import dataclass, field

from src.parser.ast_nodes import ClassDecl, FuncDecl, VarDecl
from src.semantic.errors import SemanticError


@dataclass
class ClassInfo:
    name: str
    parent: str | None
    fields: dict = field(default_factory=dict)
    methods: dict = field(default_factory=dict)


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
        )

    def validate(self):
        for info in self.classes.values():
            if info.parent and info.parent not in self.classes:
                raise SemanticError(
                    f"Unknown parent class '{info.parent}'", 1
                )

            visited = {info.name}
            parent = info.parent

            while parent:
                if parent in visited:
                    raise SemanticError(
                        f"Cyclic inheritance involving '{info.name}'", 1
                    )
                visited.add(parent)
                parent = self.classes[parent].parent

        for info in self.classes.values():
            if not info.parent:
                continue

            parent = self.classes[info.parent]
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
                        raise SemanticError(
                            f"Invalid override of method '{method_name}' "
                            f"in class '{info.name}'",
                            method.name.line,
                        )

    def lookup_field(self, class_name, field_name):
        while class_name:
            info = self.classes[class_name]
            if field_name in info.fields:
                return info.fields[field_name]
            class_name = info.parent
        return None

    def lookup_method(self, class_name, method_name):
        while class_name:
            info = self.classes[class_name]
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
