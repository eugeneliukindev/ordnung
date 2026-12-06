"""The rules that keep a part of a body before another, whatever the order of the config asks."""

from __future__ import annotations

import dataclasses
import enum
import itertools
from typing import TYPE_CHECKING

from ordnung._internal.domain.member import Statement

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator

    from ordnung._internal.domain.body import Body
    from ordnung._internal.domain.conditions import Condition

type Rule = Callable[[Body], Iterable[Constraint]]  # its constraints over a body, each pointing forward

_ENUM_HOOKS = frozenset(("_generate_next_value_", "_ignore_"))


class Reason(enum.Enum):
    """Why a part stays before another, in the words of the report."""

    HEAD = "the docstring and `from __future__` come first"
    NEEDED_AT_IMPORT = "it is needed at import"
    BARRIER = "nothing passes a barrier"

    FIELD_ORDER = "fields keep their order"
    IMPORT_ORDER = "imports keep their order"
    REGISTRATION_ORDER = "what a decorator may register keeps its order"
    CALL_ORDER = "what calls something at import keeps its order"
    OWN_MODULE = "a call given `__name__` may import its own module: it stays below what is above it"
    ENUM_HOOKS = "`_generate_next_value_` and `_ignore_` go before the members of their Enum"


@dataclasses.dataclass(frozen=True, slots=True)
class Constraint:
    """The part at `before` stays before the part at `after`: both are indices of the parts of a body."""

    before: int
    after: int
    reason: Reason


def head_first(body: Body) -> Iterator[Constraint]:
    """The docstring and the imports of `__future__` before every part after them."""
    for index, part in enumerate(body.parts):
        member = part.member
        if member is not None and (member.statement is Statement.DOCSTRING or member.name == "__future__"):
            yield from (Constraint(index, later, Reason.HEAD) for later in range(index + 1, len(body.parts)))


def needed_at_import(body: Body) -> Iterator[Constraint]:
    """A unit that defines a name before a unit that needs it at import."""
    return (Constraint(before, after, Reason.NEEDED_AT_IMPORT) for before, after in sorted(body.needs))


def barriers(body: Body) -> Iterator[Constraint]:
    """A section and a unit that stays keep their place: every part between two of them stays between them."""
    stays = [index for index, part in enumerate(body.parts) if part.member is None]

    for barrier in stays:
        previous = max((other for other in stays if other < barrier), default=-1)
        following = min((other for other in stays if other > barrier), default=len(body.parts))
        yield from (Constraint(index, barrier, Reason.BARRIER) for index in range(previous + 1, barrier))

        last = min(following, len(body.parts) - 1)  # up to the next barrier, or the end of the body
        yield from (Constraint(barrier, index, Reason.BARRIER) for index in range(barrier + 1, last + 1))


def stays_below(reason: Reason, fits: Condition, body: Body) -> Iterator[Constraint]:
    """Each part above a part that fits a condition stays above it: what fits never moves up."""
    for index, part in enumerate(body.parts):
        if part.member is not None and fits.fits(part.member):
            yield from (Constraint(earlier, index, reason) for earlier in range(index))


def keep_order_of(reason: Reason, fits: Condition, body: Body) -> Iterator[Constraint]:
    """The parts that fit a condition, such as fields, in the order they have: each before the next that fits."""
    chain = [index for index, part in enumerate(body.parts) if part.member is not None and fits.fits(part.member)]
    return (Constraint(before, after, reason) for before, after in itertools.pairwise(chain))


def enum_hooks_first(is_member: Condition, body: Body) -> Iterator[Constraint]:
    """What an Enum reads as it makes its members, before each member below it.

    `auto()` calls `_generate_next_value_` by no name, and `_ignore_` set after a name it lists is an error.
    """
    for index, part in enumerate(body.parts):
        if part.member is not None and part.member.name in _ENUM_HOOKS:
            yield from (
                Constraint(index, later, Reason.ENUM_HOOKS)
                for later, other in enumerate(body.parts)
                if later > index and other.member is not None and is_member.fits(other.member)
            )
