"""The rules that keep a part of a body before another, whatever the order of the config asks."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from functools import partial
from itertools import pairwise
from typing import TYPE_CHECKING

from ordnung._internal.domain.body import Barrier, BodyKind
from ordnung._internal.domain.conditions import Calls, Is, Named, PassesModuleName
from ordnung._internal.domain.groups import APP, IS_ENUM_MEMBER, IS_FIELD, LOGGER, InGroup
from ordnung._internal.domain.member import Member, Statement

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator

    from ordnung._internal.domain.body import Body, Part
    from ordnung._internal.domain.conditions import Condition

# its constraints over a body, each pointing forward
type SafetyRule = Callable[[Body], Iterable[Constraint]]

# An annotation can affect a generated signature even when its display group is a class variable.
_FIELD_ORDER = Is(Statement.ANNOTATION) | IS_FIELD | IS_ENUM_MEMBER
_HEAD = Is(Statement.DOCSTRING) | Named("__future__")
_ENUM_HOOKS = Named("_generate_next_value_", "_ignore_")
_IMPORTS = Is(Statement.IMPORT, Statement.TYPE_CHECKING_BLOCK)
# a logger is made by its name alone: the order of calls is nothing to it
_CALLS_AT_IMPORT = Calls() & ~InGroup(LOGGER)
# a logger only names itself after the module, and an app finds its files by the name: neither imports the module
_GIVEN_MODULE_NAME = PassesModuleName() & ~InGroup(LOGGER, APP)


class Reason(Enum):
    """Why a part stays before another, in the words of the report."""

    HEAD = "the docstring and `from __future__` come first"
    IMPORT_DEPENDENCY = "it is needed at import"
    SHADOWS = "it binds a name read above it, which would then mean it"
    BARRIER = "nothing passes a barrier"

    FIELD_ORDER = "annotations, fields and enum members keep their relative order"
    IMPORT_ORDER = "imports keep their order"
    REGISTRATION_ORDER = "what a decorator may register keeps its order"
    SUBCLASS_ORDER = "the classes a base class registers keep their order"
    CALL_ORDER = "what runs code at import, a call or an import, keeps its order"
    OWN_MODULE = "a call given `__name__` may import its own module: it stays below what is above it"
    ENUM_HOOKS = "`_generate_next_value_` and `_ignore_` go before the members of their Enum"


@dataclass(frozen=True, slots=True)
class Constraint:
    """The part at `before` stays before the part at `after`: both are indices of the parts of a body."""

    before: int
    after: int
    reason: Reason
    # the part `after` depends on at import that depends on `before` in turn
    through: int | None = None


def safety_rules(kind: BodyKind, *, registers: Condition, registering_bases: Condition) -> tuple[SafetyRule, ...]:
    """The rules a body of a kind keeps.

    `registers` matches a member whose decorator may register it, `registering_bases` a class whose base registers it.
    """
    rules: tuple[SafetyRule, ...] = (
        head_first,
        import_dependencies,
        binders_below_readers,
        barriers,
        partial(keeps_order_among, _IMPORTS, Reason.IMPORT_ORDER),
        partial(keeps_order_among, registers, Reason.REGISTRATION_ORDER),
        partial(subclasses_keep_order, registering_bases),
        # an import runs a module: it never passes a call, such as `pytest.importorskip` above it
        partial(keeps_order_among, _CALLS_AT_IMPORT | _IMPORTS, Reason.CALL_ORDER),
        partial(never_moves_up, _GIVEN_MODULE_NAME, Reason.OWN_MODULE),
    )
    if kind is BodyKind.MODULE:
        return rules
    return (
        *rules,
        partial(keeps_order_among, _FIELD_ORDER, Reason.FIELD_ORDER),
        partial(enum_hooks_first, IS_ENUM_MEMBER),
    )


def head_first(body: Body) -> Iterator[Constraint]:
    """The docstring and the imports of `__future__` before every part after them."""
    for index, part in enumerate(body.parts):
        if _fits(_HEAD, part):
            yield from (Constraint(index, later, Reason.HEAD) for later in range(index + 1, len(body.parts)))


def import_dependencies(body: Body) -> Iterator[Constraint]:
    """A part that defines a name before a part that depends on it at import."""
    return (
        Constraint(dependency.definer, dependency.dependent, Reason.IMPORT_DEPENDENCY, dependency.through)
        for dependency in sorted(body.dependencies)
    )


def binders_below_readers(body: Body) -> Iterator[Constraint]:
    """A part that binds a name after a part that reads the name at import as the scopes around know it."""
    return (Constraint(reader, binder, Reason.SHADOWS) for reader, binder in sorted(body.shadows))


def barriers(body: Body) -> Iterator[Constraint]:
    """A barrier keeps its place: every part between two barriers stays between them."""
    stays = [index for index, part in enumerate(body.parts) if isinstance(part.content, Barrier)]

    for barrier in stays:
        previous = max((other for other in stays if other < barrier), default=-1)
        following = min((other for other in stays if other > barrier), default=len(body.parts))
        yield from (Constraint(index, barrier, Reason.BARRIER) for index in range(previous + 1, barrier))

        # up to the next barrier, or the end of the body
        last = min(following, len(body.parts) - 1)
        yield from (Constraint(barrier, index, Reason.BARRIER) for index in range(barrier + 1, last + 1))


def keeps_order_among(members: Condition, reason: Reason, body: Body) -> Iterator[Constraint]:
    """The members that match, such as the fields, keep the order they have among themselves."""
    chain = [index for index, part in enumerate(body.parts) if _fits(members, part)]
    return (Constraint(before, after, reason) for before, after in pairwise(chain))


def subclasses_keep_order(bases: Condition, body: Body) -> Iterator[Constraint]:
    """The classes of a base that registers its subclasses, as a model of Django, keep their order among themselves.

    A class counts when a base of it matches, or when it inherits from a class of the body that counts.
    """
    owner = body.owner
    prefix = "" if owner is None else f"{owner.name}."
    counted: set[str] = set()
    chain: list[int] = []
    for index, part in enumerate(body.parts):
        member = part.content
        if not isinstance(member, Member) or member.statement is not Statement.CLASS:
            continue
        if bases.matches(member) or member.bases & counted:
            counted.add(f"{prefix}{member.name}")
            chain.append(index)
    return (Constraint(before, after, Reason.SUBCLASS_ORDER) for before, after in pairwise(chain))


def never_moves_up(members: Condition, reason: Reason, body: Body) -> Iterator[Constraint]:
    """A member that matches never moves up: all that is above it stays above it."""
    for index, part in enumerate(body.parts):
        if _fits(members, part):
            yield from (Constraint(earlier, index, reason) for earlier in range(index))


def enum_hooks_first(members: Condition, body: Body) -> Iterator[Constraint]:
    """What an Enum reads as it makes its members, of `members`, goes before each member below it.

    `auto()` calls `_generate_next_value_` by no name, and `_ignore_` set after a name it lists is an error.
    """
    for index, part in enumerate(body.parts):
        if _fits(_ENUM_HOOKS, part):
            yield from (
                Constraint(index, later, Reason.ENUM_HOOKS)
                for later, other in enumerate(body.parts)
                if later > index and _fits(members, other)
            )


def _fits(condition: Condition, part: Part) -> bool:
    """Whether a part is a member that matches; a barrier matches nothing."""
    return isinstance(part.content, Member) and condition.matches(part.content)
