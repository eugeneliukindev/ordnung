"""A body to order: the module or a class, its parts in the order of the source, and what each needs at import."""

from __future__ import annotations

import dataclasses
import enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ordnung._internal.domain.member import Member


class BodyKind(enum.StrEnum):
    """What a body is the body of: a module or a class."""

    MODULE = "module"
    CLASS = "class"


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class Part:
    """A part of a body: a unit that may move, a unit that stays where it is, or the comments that head a section."""

    member: Member | None  # `None` for a barrier: a unit that stays, or a section
    is_section: bool
    line: int  # of the first statement; of the statement below it for a section
    column: int


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class Owner:
    """The class a body is of."""

    name: str  # dotted from the module, as `Outer.Inner`
    line: int
    member: Member  # the class itself, as a member of the body around it


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class Body:
    """The body of a module or of a class, in the order of the source."""

    owner: Owner | None  # `None` for the module
    parts: tuple[Part, ...]
    # indices of `parts`: a part, and a later one that needs it at import
    needs: frozenset[tuple[int, int]]
    # indices of `parts`: a part, and another that reads what it defines, at import or later
    reads: frozenset[tuple[int, int]] = frozenset()

    @property
    def kind(self) -> BodyKind:
        """Whether the body is that of the module or of a class."""
        return BodyKind.MODULE if self.owner is None else BodyKind.CLASS
