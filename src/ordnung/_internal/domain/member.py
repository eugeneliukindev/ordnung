"""A member of a module or of a class: the kind of statement it is, its name, and what is known of it."""

from __future__ import annotations

import dataclasses
import enum


class Statement(enum.Enum):
    """The kind of statement a member is written as."""

    DOCSTRING = enum.auto()
    IMPORT = enum.auto()
    TYPE_CHECKING_BLOCK = enum.auto()  # `if TYPE_CHECKING:`
    MAIN = enum.auto()

    ASSIGNMENT = enum.auto()
    ANNOTATION = enum.auto()
    TYPE_ALIAS = enum.auto()

    FUNCTION = enum.auto()
    CLASS = enum.auto()

    OTHER = enum.auto()  # code that runs for its effect: it stays where it is


class Visibility(enum.StrEnum):
    """How a name tells who may use it."""

    PUBLIC = "public"
    PRIVATE = "private"
    MANGLED = "mangled"
    DUNDER = "dunder"
    SUNDER = "sunder"


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class Member:
    """A member of a body, as the rules of order see it: what the conditions of the groups read, and nothing else.

    A full name goes through the imports, with no `builtins.` before a built-in name: `@cache` after
    `from functools import cache` is `functools.cache`, `@property` is `property`.
    """

    statement: Statement
    name: str = ""  # an import is named by its module, a docstring by nothing

    decorators: frozenset[str] = frozenset()
    bases: frozenset[str] = frozenset()
    metaclass: str = ""

    annotation: str = ""  # of `x: Final[int]`, `typing.Final`
    value: str = ""  # what is called, subscripted or named on the right of an assignment

    is_async: bool = False
    refers_to_member: bool = False  # the value is the name of another member of the body: an alias
    calls: bool = False  # the value calls something as the module is imported
    passes_module_name: bool = False  # the value passes `__name__` to a call, which may import the module itself
    assignments_are_fields: bool = False  # of the body: an Enum, or an order of some classes that says so

    @property
    def visibility(self) -> Visibility:
        """The visibility of the name; a member with no name is public."""
        name = self.name

        if name.startswith("__") and name.endswith("__") and len(name) > 4:  # noqa: PLR2004  # past the underscores
            return Visibility.DUNDER
        if name.startswith("__"):
            return Visibility.MANGLED
        if name.startswith("_") and name.endswith("_") and len(name) > 2:  # noqa: PLR2004  # past the underscores
            return Visibility.SUNDER
        if name.startswith("_"):
            return Visibility.PRIVATE
        return Visibility.PUBLIC
