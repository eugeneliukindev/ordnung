"""A body to order: the module or a class, its parts in the order of the source, and what each depends on at import."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ordnung._internal.domain.member import Member


class BodyKind(StrEnum):
    """What a body is the body of: a module or a class."""

    MODULE = "module"
    CLASS = "class"


class Barrier(Enum):
    """A part that is no member and stays where it is, by what a report calls it; never equal to a name of a group."""

    # code that stays: it runs for its effect, or a comment keeps it
    CODE = "barrier"
    # the comments that head a section
    SECTION = "section"


@dataclass(frozen=True, slots=True, kw_only=True)
class Part:
    """A part of a body: a member, which may move, or a barrier, which stays where it is and lets nothing pass."""

    holds: Member | Barrier
    # of the first statement; of the statement below it for a section
    line: int
    column: int


@dataclass(frozen=True, slots=True, kw_only=True)
class Owner:
    """The class a body is of."""

    # dotted from the module, as `Outer.Inner`
    name: str
    line: int
    # the class itself, as a member of the body around it
    member: Member


@dataclass(frozen=True, slots=True, order=True)
class Dependency:
    """A part, and a later one that depends on it at import: indices of the parts of a body."""

    definer: int
    dependent: int
    # the part the dependent reads at import that reads the definer in turn; `None` when it reads the definer itself
    through: int | None = field(default=None, compare=False)


@dataclass(frozen=True, slots=True, kw_only=True)
class Body:
    """The body of a module or of a class, in the order of the source."""

    # `None` for the module
    owner: Owner | None
    parts: tuple[Part, ...]
    dependencies: frozenset[Dependency]
    # indices of `parts`: a part, and another that reads what it defines, at import or later
    reads: frozenset[tuple[int, int]] = frozenset()
    # indices of `parts`: a part that reads a name at import as the scopes around know it, and a later one that binds it
    shadows: frozenset[tuple[int, int]] = frozenset()

    @property
    def kind(self) -> BodyKind:
        """Whether the body is that of the module or of a class."""
        return BodyKind.MODULE if self.owner is None else BodyKind.CLASS
