"""Which group of an order a member goes to, and which order the members of a class take."""

from __future__ import annotations

import dataclasses
import enum
from typing import TYPE_CHECKING

from ordnung._internal.domain.groups import BuiltinGroup, classify
from ordnung._internal.domain.member import Visibility

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from ordnung._internal.domain.conditions import Condition
    from ordnung._internal.domain.member import Member


class Sort(enum.StrEnum):
    """The order of the members inside one group."""

    SOURCE = "source"
    NAME = "name"
    CALLS = "calls"  # each member above what it calls, as a newspaper reads: the story, then the details


@dataclasses.dataclass(frozen=True, slots=True)
class UserGroup:
    """A group of the user: its name, the condition of its members, and how it sorts them."""

    name: str
    condition: Condition
    sort: Sort | None = None  # the sort of the order when not set

    def fits(self, member: Member) -> bool:
        """Whether a member is of the group."""
        return self.condition.fits(member)


@dataclasses.dataclass(frozen=True, slots=True)
class Rest:
    """The place of the members of no group an order lists: `*`."""

    name: str = "*"


@dataclasses.dataclass(frozen=True, slots=True)
class AnyPrivate:
    """The place of the private members no group of the order takes for their kind of name: `private` or `mangled`.

    `private` takes `_x`, `__x` and `_x_`; `mangled` takes `__x` alone.
    """

    name: str
    visibilities: frozenset[Visibility]

    def fits(self, member: Member) -> bool:
        """Whether a member has a name of these visibilities."""
        return member.visibility in self.visibilities


type Place = BuiltinGroup | UserGroup | AnyPrivate | Rest


ANY_PRIVATE = (
    AnyPrivate(name="private", visibilities=frozenset((Visibility.PRIVATE, Visibility.MANGLED, Visibility.SUNDER))),
    AnyPrivate(name="mangled", visibilities=frozenset((Visibility.MANGLED,))),
)


@dataclasses.dataclass(frozen=True, slots=True)
class Rank:
    """The place of a member in an order: the index of its group, and how the group sorts its members."""

    index: int
    group: str
    sort: Sort


class Order:
    """The places of one order, of a module or of a class, and the rule that picks one for a member."""

    __slots__ = ("_any_private", "_builtin", "_listed", "_rest", "_sort", "_sorts", "_user_groups")

    def __init__(
        self,
        places: Sequence[Place],
        *,
        builtin: Sequence[BuiltinGroup],
        sort: Sort,
        sorts: Mapping[BuiltinGroup, Sort] | None = None,
    ) -> None:
        """Take the places top down, the built-in groups of the scope, and the sort of a group that sets none.

        `sorts` gives a built-in group a sort of its own, as a nested order does for the groups in it.
        """
        self._builtin = builtin
        self._sort = sort
        self._sorts = sorts or {}

        self._user_groups: list[tuple[int, UserGroup]] = []
        self._listed: dict[BuiltinGroup, int] = {}
        self._rest = len(places)
        any_private: list[tuple[int, AnyPrivate]] = []
        for index, place in enumerate(places):
            match place:
                case UserGroup():
                    self._user_groups.append((index, place))
                case BuiltinGroup():
                    self._listed[place] = index
                case AnyPrivate():
                    any_private.append((index, place))
                case _:  # `*`, the one place left
                    self._rest = index

        # the narrower place first, so `mangled` takes `__x` before `private` does
        self._any_private = sorted(any_private, key=lambda pair: len(pair[1].visibilities))

    def rank(self, member: Member) -> Rank:
        """The place of a member.

        It is the first group of the user the member fits, else the deepest built-in group listed; of two built-in
        groups as deep, on two branches of the tree, a variant for a kind of name wins, as `private-method`, then the one
        earlier in the order. A private member with no variant listed goes to `mangled` or `private`, when listed.
        """
        user_group = next(((at, group) for at, group in self._user_groups if group.fits(member)), None)
        if user_group is not None:
            at, group = user_group
            return Rank(index=at, group=group.name, sort=group.sort or self._sort)

        listed = [self._nearest_listed(fitting) for fitting in classify(member, self._builtin)]
        candidates = [nearest for nearest in listed if nearest is not None]
        best = max(
            candidates,
            key=lambda candidate: (candidate.depth, candidate.variant_of is not None, -self._listed[candidate]),
            default=None,
        )

        any_private = next(((at, place) for at, place in self._any_private if place.fits(member)), None)
        if any_private is not None and (best is None or best.variant_of is None):
            at, place = any_private
            return Rank(index=at, group=place.name, sort=self._sort)

        if best is None:
            return Rank(index=self._rest, group=Rest().name, sort=self._sort)
        return Rank(index=self._listed[best], group=best.name, sort=self._sorts.get(best, self._sort))

    def _nearest_listed(self, group: BuiltinGroup) -> BuiltinGroup | None:
        """The group itself, or the nearest of its parents, that the order lists."""
        nearest: BuiltinGroup | None = group
        while nearest is not None and nearest not in self._listed:
            nearest = nearest.parent

        return nearest


@dataclasses.dataclass(frozen=True, slots=True)
class ClassOrder:
    """The order of the members of a class, and what an assignment with no annotation is in it."""

    name: str | None  # the name of the order of some classes; `None` for the order of `[class]`
    order: Order
    assignments_are_fields: bool


class ClassOrders:
    """The orders of some classes, tried in their order, and the order of a class none matches."""

    __slots__ = ("_default", "_orders")

    def __init__(self, orders: Sequence[tuple[Condition, ClassOrder]], *, default: ClassOrder) -> None:
        """Take each order with the condition of its classes, the first fit winning, and the order of the rest."""
        self._orders = orders
        self._default = default

    def order_for(self, member: Member) -> ClassOrder:
        """The order of a class, by the class itself as a member."""
        return next((order for fits, order in self._orders if fits.fits(member)), self._default)
