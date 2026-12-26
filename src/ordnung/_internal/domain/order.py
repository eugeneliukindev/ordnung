"""Which group of an order a member goes to, and which order the members of a class take."""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING

from ordnung._internal.domain.groups import BuiltinGroup, classify
from ordnung._internal.domain.semantics import ClassSemantics, FieldSemantics
from ordnung._internal.ir.member import Visibility

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from ordnung._internal.domain.conditions import Condition
    from ordnung._internal.domain.semantics import PlainAssignments
    from ordnung._internal.ir.member import Member


type Entry = BuiltinGroup | UserGroup | AnyPrivate | Rest


@dataclass(frozen=True, slots=True)
class AnyPrivate:
    """The entry of the private members no group of the order takes for their kind of name: `private` or `mangled`.

    `private` takes `_x`, `__x` and `_x_`; `mangled` takes `__x` alone.
    """

    name: str
    visibilities: frozenset[Visibility]

    def matches(self, member: Member) -> bool:
        """Whether a member has a name of these visibilities."""
        return member.visibility in self.visibilities


ANY_PRIVATE = (
    AnyPrivate(name="private", visibilities=frozenset((Visibility.PRIVATE, Visibility.MANGLED, Visibility.SUNDER))),
    AnyPrivate(name="mangled", visibilities=frozenset((Visibility.MANGLED,))),
)


class Sort(StrEnum):
    """The order of the members inside one group."""

    SOURCE = "source"
    NAME = "name"
    # each member above what it calls, as a newspaper reads: the story, then the details
    CALLS = "calls"


@dataclass(frozen=True, slots=True)
class UserGroup:
    """A group of the user: its name, the condition of its members, and how it sorts them."""

    name: str
    condition: Condition
    # the sort of the order when not set
    sort: Sort | None = None


@dataclass(frozen=True, slots=True)
class Rest:
    """The entry of the members of no group an order lists: `*`."""

    name: str = "*"


@dataclass(frozen=True, slots=True)
class Rank:
    """The entry of a member in an order: its index among the entries, the name of its group, and how it sorts."""

    entry_index: int
    group: str
    sort: Sort


@dataclass(frozen=True, slots=True)
class GroupedMember:
    """A member by its name and the name of its group."""

    # empty for a block with no name, such as `if TYPE_CHECKING:`
    name: str
    group: str


@dataclass(frozen=True, slots=True)
class RankedMember:
    """A member that may move, with the entry its group gives it."""

    member: Member
    rank: Rank

    @property
    def grouped(self) -> GroupedMember:
        """The member by its name and its group."""
        return GroupedMember(self.member.name, self.rank.group)


class Order:
    """The entries of one order, of a module or of a class, and the rule that picks one for a member."""

    __slots__ = ("_any_private", "_builtin", "_listed", "_rest", "_sort", "_sorts", "_user_groups")

    def __init__(
        self,
        entries: Sequence[Entry],
        *,
        builtin: Sequence[BuiltinGroup],
        sort: Sort,
        sorts: Mapping[BuiltinGroup, Sort] | None = None,
    ) -> None:
        """Take the entries top down, the built-in groups of the scope, and the sort of a group that sets none.

        `sorts` gives a built-in group a sort of its own, as a nested order does for the groups in it.
        """
        self._builtin = builtin
        self._sort = sort
        self._sorts = sorts or {}

        self._user_groups: list[tuple[int, UserGroup]] = []
        self._listed: dict[BuiltinGroup, int] = {}
        self._rest = len(entries)
        any_private: list[tuple[int, AnyPrivate]] = []
        for index, entry in enumerate(entries):
            match entry:
                case UserGroup():
                    self._user_groups.append((index, entry))
                case BuiltinGroup():
                    self._listed[entry] = index
                case AnyPrivate():
                    any_private.append((index, entry))
                # `*`, the one entry left
                case _:
                    self._rest = index

        # the narrower entry first, so `mangled` takes `__x` before `private` does
        self._any_private = sorted(any_private, key=lambda pair: len(pair[1].visibilities))

    def rank(self, member: Member) -> Rank:
        """The entry of a member.

        It is the first group of the user the member matches, else the deepest built-in group listed; of two built-in
        groups as deep, on two branches of the tree, a variant for a kind of name wins, as `private-method`, then the one
        earlier in the order. A private member with no variant listed goes to `mangled` or `private`, when listed.
        """
        user_group = next(((at, group) for at, group in self._user_groups if group.condition.matches(member)), None)
        if user_group is not None:
            at, group = user_group
            return Rank(entry_index=at, group=group.name, sort=group.sort or self._sort)

        listed = [self._nearest_listed(matching) for matching in classify(member, self._builtin)]
        candidates = [nearest for nearest in listed if nearest is not None]
        best = max(
            candidates,
            key=lambda candidate: (candidate.depth, candidate.variant_of is not None, -self._listed[candidate]),
            default=None,
        )

        any_private = next(((at, entry) for at, entry in self._any_private if entry.matches(member)), None)
        if any_private is not None and (best is None or best.variant_of is None):
            at, entry = any_private
            return Rank(entry_index=at, group=entry.name, sort=self._sort)

        if best is None:
            return Rank(entry_index=self._rest, group=Rest().name, sort=self._sort)
        return Rank(entry_index=self._listed[best], group=best.name, sort=self._sorts.get(best, self._sort))

    def _nearest_listed(self, group: BuiltinGroup) -> BuiltinGroup | None:
        """The group itself, or the nearest of its parents, that the order lists."""
        nearest: BuiltinGroup | None = group
        while nearest is not None and nearest not in self._listed:
            nearest = nearest.parent

        return nearest


@dataclass(frozen=True, slots=True, kw_only=True)
class ClassOrder:
    """An order of the members of the classes its `match` matches, and what an assignment with no annotation is in it."""

    # the name of a class order of `class.rules` or `class.builtin`; `None` for `class.order`
    name: str | None
    match: Condition
    order: Order
    plain_assignments: PlainAssignments | None
    semantics: ClassSemantics | None = None
    automatic: bool = False

    def matches(self, member: Member, inherited: Member) -> bool:
        """Only automatic integrations follow known local base classes."""
        return self.match.matches(inherited if self.automatic else member)


@dataclass(frozen=True, slots=True, kw_only=True)
class ClassOrderSelector:
    """The class orders, tried in turn, and the default for a class none matches."""

    orders: tuple[ClassOrder, ...]
    default: ClassOrder
    models: tuple[tuple[Condition, ClassSemantics], ...]

    def select(self, member: Member) -> tuple[ClassOrder, ClassSemantics]:
        """Resolve placement separately from the model's attribute semantics."""
        inherited = replace(member, bases=member.bases | member.ancestors) if member.ancestors else member
        selected = next(
            (order for order in self.orders if order.matches(member, inherited)),
            self.default,
        )

        # A test layout or a custom rule must never hide an actual model, especially an enum.
        semantics = next((model for match, model in self.models if match.matches(inherited)), selected.semantics)
        return selected, semantics or FieldSemantics()
