"""A member of a module or of a class: the kind of statement it is, its name, and what is known of it."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, StrEnum, auto


class PlainAssignments(StrEnum):
    """How to classify unannotated assignments in a class body."""

    CLASS_VARIABLE = "class-variable"
    FIELD = "field"


class BuiltinOrder(StrEnum):
    """Names of the built-in class orders available to rules and automatic selection."""

    ATTRS = "attrs"
    DATACLASS = "dataclass"
    DJANGO = "django"
    DRF = "drf"
    MSGSPEC = "msgspec"
    SQLMODEL = "sqlmodel"
    PYTEST = "pytest"
    ENUM = "enum"
    PYDANTIC = "pydantic"
    SQLALCHEMY = "sqlalchemy"
    UNITTEST = "unittest"


class AttributeKind(StrEnum):
    """What the declaration represents in the enclosing class."""

    ATTRIBUTE = "attribute"
    CLASS_VARIABLE = "class-variable"
    FIELD = "field"
    ENUM_MEMBER = "enum-member"


class Statement(Enum):
    """The kind of statement a member is written as."""

    DOCSTRING = auto()
    IMPORT = auto()
    TYPE_CHECKING_BLOCK = auto()
    MAIN = auto()

    ASSIGNMENT = auto()
    ANNOTATION = auto()
    TYPE_ALIAS = auto()

    FUNCTION = auto()
    CLASS = auto()

    # code that runs for its effect: it stays where it is
    OTHER = auto()


class Visibility(StrEnum):
    """How a name tells who may use it."""

    PUBLIC = "public"
    PRIVATE = "private"
    MANGLED = "mangled"
    DUNDER = "dunder"
    SUNDER = "sunder"


@dataclass(frozen=True, slots=True)
class Annotation:
    """Keep the original outer name for filters and the qualified type under Annotated."""

    name: str = ""
    qualified_type: str = ""
    postponed_string: bool = False


@dataclass(frozen=True, slots=True, kw_only=True)
class Member:
    """A member of a body, as the rules of order see it: what the conditions of the groups read, and nothing else.

    A full name goes through the imports, with no `builtins.` before a built-in name: `@cache` after
    `from functools import cache` is `functools.cache`, `@property` is `property`.
    """

    statement: Statement
    # an import is named by its module, a docstring by nothing
    name: str = ""

    decorators: frozenset[str] = frozenset()
    bases: frozenset[str] = frozenset()
    metaclass: str = ""

    # of `x: Final[int]`, `typing.Final`
    annotation: Annotation = Annotation()
    # what is called, subscripted or named on the right of an assignment
    value: str = ""

    is_async: bool = False
    refers_to_member: bool = False
    calls: bool = False
    # the value passes `__name__` to a call, which may import the module itself
    passes_module_name: bool = False
    attribute: AttributeKind = AttributeKind.ATTRIBUTE
    has_default: bool = False
    # Known local ancestors, separate from direct bases used by user filters.
    ancestors: frozenset[str] = frozenset()
    auto_attribs: bool | None = None

    @property
    def visibility(self) -> Visibility:
        """The visibility of the name; a member with no name is public."""
        name = self.name

        # something between the underscores
        if name.startswith("__") and name.endswith("__") and name[2:-2]:
            return Visibility.DUNDER
        if name.startswith("__"):
            return Visibility.MANGLED
        if name.startswith("_") and name.endswith("_") and name[1:-1]:
            return Visibility.SUNDER
        if name.startswith("_"):
            return Visibility.PRIVATE
        return Visibility.PUBLIC
