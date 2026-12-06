"""A body to order: the module or a class, its parts in the order of the source, and what each needs at import."""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ordnung._internal.domain.member import Member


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
    needs: frozenset[tuple[int, int]]  # indices of `parts`: a unit, and a later one that needs it at import
    reads: frozenset[tuple[int, int]] = (
        frozenset()
    )  # indices of `parts`: a unit, and another that reads what it defines
