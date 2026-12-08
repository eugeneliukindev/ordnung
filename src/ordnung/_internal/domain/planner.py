"""The order of a body decided: the parts in order, the members that move, and where each member goes and why."""

from __future__ import annotations

import bisect
import heapq
from collections import defaultdict
from dataclasses import dataclass, replace
from graphlib import TopologicalSorter
from typing import TYPE_CHECKING

from ordnung._internal.domain.body import Barrier
from ordnung._internal.domain.groups import ENUM
from ordnung._internal.domain.member import Member, Statement
from ordnung._internal.domain.order import Sort
from ordnung._internal.domain.rules import Reason, safety_rules

if TYPE_CHECKING:
    from collections.abc import Collection, Sequence

    from ordnung._internal.domain.body import Body, BodyKind, Owner
    from ordnung._internal.domain.conditions import Condition
    from ordnung._internal.domain.order import ClassOrders, Order, Rank
    from ordnung._internal.domain.rules import Constraint, SafetyRule


type _Key = tuple[int, str, int]


@dataclass(frozen=True, slots=True)
class GroupedMember:
    """A member by its name and the name of its group."""

    # empty for a block with no name, such as `if TYPE_CHECKING:`
    name: str
    group: str


@dataclass(frozen=True, slots=True, kw_only=True)
class Move:
    """A member out of order: where it is, and the member it must come right after, if any."""

    body_kind: BodyKind
    member: GroupedMember
    line: int
    column: int
    # `None` when it must come first
    after: GroupedMember | None


@dataclass(frozen=True, slots=True, kw_only=True)
class Hold:
    """Why a member stays below a member of a group that comes after its own: what it stays after, and the rule."""

    after: GroupedMember | Barrier
    # of what it stays after; of the member below it for a section
    line: int
    reason: Reason
    # the member it depends on at import that depends on `after` in turn
    through: GroupedMember | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Placement:
    """A member as ordnung places it, or code that stays: its body, its group, and what holds it, if anything."""

    # `None` in the module
    owner: Owner | None
    # the name of the class order that orders the class; `None` for `class.group-order`
    order_name: str | None
    line: int
    member: GroupedMember | Barrier
    hold: Hold | None


@dataclass(frozen=True, slots=True, kw_only=True)
class Plan:
    """What is decided for a body: the permutation of its parts, the members that move, and where each goes."""

    # the indices of the parts of the body, in the order decided
    permutation: tuple[int, ...]
    # of each part, the index of the entry of its group in the order; `None` for a barrier
    entry_indices: tuple[int | None, ...]
    moves: tuple[Move, ...]
    # in the order of the source
    placements: tuple[Placement, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class Planner:
    """Decides a body's order: the module order, or the first class order that matches."""

    module_order: Order
    class_orders: ClassOrders
    # a member whose decorator may register it
    registers: Condition
    # a class whose base registers its subclasses in order
    registering_bases: Condition

    def plan(self, body: Body) -> Plan:
        """The plan of a body, its classes and the members that depend on each other at import kept apart."""
        rules = safety_rules(body.kind, registers=self.registers, registering_bases=self.registering_bases)
        if body.owner is None:
            return _plan(body, self.module_order, rules, order_name=None)

        class_order = self.class_orders.order_for(body.owner.member)
        if class_order.assignments_are_fields or ENUM.matches(body.owner.member):
            body = _with_fields(body)
        return _plan(body, class_order.order, rules, order_name=class_order.name)


@dataclass(frozen=True, slots=True)
class _RankedMember:
    """A member that may move, with the entry its group gives it."""

    member: Member
    rank: Rank

    @property
    def grouped(self) -> GroupedMember:
        """The member by its name and its group."""
        return GroupedMember(self.member.name, self.rank.group)


def _plan(body: Body, order: Order, rules: Sequence[SafetyRule], *, order_name: str | None) -> Plan:
    ranks = [
        _RankedMember(part.holds, order.rank(part.holds)) if isinstance(part.holds, Member) else part.holds
        for part in body.parts
    ]
    constraints = [constraint for rule in rules for constraint in rule(body)]
    permutation = _topological_sort(ranks, constraints, body.reads)

    return Plan(
        permutation=tuple(permutation),
        entry_indices=tuple(None if isinstance(ranked, Barrier) else ranked.rank.entry_index for ranked in ranks),
        moves=tuple(_moves(body, ranks, permutation)),
        placements=tuple(_placements(body, ranks, constraints, order_name=order_name)),
    )


def _with_fields(body: Body) -> Body:
    """The body with each assignment a field, as in an Enum or a class whose order says so."""
    assignments = {Statement.ASSIGNMENT, Statement.ANNOTATION}
    parts = [
        replace(part, holds=replace(part.holds, assignments_are_fields=True))
        if isinstance(part.holds, Member) and part.holds.statement in assignments
        else part
        for part in body.parts
    ]
    return replace(body, parts=tuple(parts))


def _topological_sort(  # noqa: WPS210 - the sort and the heap of what is free, side by side
    ranks: Sequence[_RankedMember | Barrier],
    constraints: Sequence[Constraint],
    reads: Collection[tuple[int, int]],
) -> list[int]:
    """The indices of the parts in order, each a member or a barrier: of those free to go, the earliest.

    A stable topological sort: of two as early, the one of the earlier group goes first, then the earlier in the
    source, or the lower name under `sort = "name"`, or the one `reads` tells is read later under `sort = "calls"`.
    """
    keys = _sort_keys(ranks, constraints, _calls_first(ranks, reads))

    sorter: TopologicalSorter[int] = TopologicalSorter(dict.fromkeys(range(len(ranks)), ()))
    for constraint in constraints:
        sorter.add(constraint.after, constraint.before)
    sorter.prepare()

    ready: list[tuple[_Key, int]] = []
    permutation: list[int] = []
    while sorter.is_active():
        for free in sorter.get_ready():
            heapq.heappush(ready, (keys[free], free))
        _, chosen = heapq.heappop(ready)
        permutation.append(chosen)
        sorter.done(chosen)

    return permutation


def _longest_increasing(sequence: Sequence[int]) -> set[int]:
    """The numbers of a longest increasing subsequence."""
    # the position in `sequence` of the smallest tail of a run of each length
    tails: list[int] = []
    previous: list[int | None] = [None for _ in sequence]
    for position, number in enumerate(sequence):
        length = bisect.bisect_left(tails, number, key=sequence.__getitem__)
        previous[position] = tails[length - 1] if length else None

        if length == len(tails):
            tails.append(position)
        else:
            tails[length] = position

    kept: set[int] = set()
    cursor = tails[-1] if tails else None
    while cursor is not None:
        kept.add(sequence[cursor])
        cursor = previous[cursor]

    return kept


def _moves(body: Body, ranks: Sequence[_RankedMember | Barrier], permutation: Sequence[int]) -> list[Move]:
    """The members outside the longest run that kept its order, each against the member it now follows."""
    kept = _longest_increasing(permutation)
    moves: list[Move] = []
    for position, index in enumerate(permutation):
        ranked = ranks[index]
        if index in kept or isinstance(ranked, Barrier):
            continue

        previous = ranks[permutation[position - 1]] if position else None
        part = body.parts[index]
        moves.append(
            Move(
                body_kind=body.kind,
                member=ranked.grouped,
                line=part.line,
                column=part.column,
                after=previous.grouped if isinstance(previous, _RankedMember) else None,
            ),
        )

    return moves


def _placements(
    body: Body,
    ranks: Sequence[_RankedMember | Barrier],
    constraints: Sequence[Constraint],
    *,
    order_name: str | None,
) -> list[Placement]:
    """Each member and each barrier of code with its group; a member kept below a later group, with what keeps it."""
    placements: list[Placement] = []
    for index, (part, ranked) in enumerate(zip(body.parts, ranks, strict=True)):
        if ranked is Barrier.SECTION:
            continue

        hold = None
        if isinstance(ranked, _RankedMember):
            holds = (_hold(constraint, ranked, ranks, body) for constraint in constraints if constraint.after == index)
            hold = next((found for found in holds if found is not None), None)
        member = ranked.grouped if isinstance(ranked, _RankedMember) else ranked
        placements.append(Placement(owner=body.owner, order_name=order_name, line=part.line, member=member, hold=hold))

    return placements


def _hold(
    constraint: Constraint, ranked: _RankedMember, ranks: Sequence[_RankedMember | Barrier], body: Body
) -> Hold | None:
    """The hold of a constraint on a member: when what it keeps the member below is of a later group.

    A barrier holds a member when a member above it is of a later group; a section, by the line of the member below it.
    """
    before = ranks[constraint.before]
    if isinstance(before, Barrier):
        above = ranks[: constraint.before]
        if not any(
            isinstance(other, _RankedMember) and other.rank.entry_index > ranked.rank.entry_index for other in above
        ):
            return None
        after: GroupedMember | Barrier = before
    elif before.rank.entry_index <= ranked.rank.entry_index:
        return None
    else:
        after = before.grouped

    through = None if constraint.through is None else ranks[constraint.through]
    return Hold(
        after=after,
        line=body.parts[constraint.before].line,
        reason=constraint.reason,
        through=through.grouped if isinstance(through, _RankedMember) else None,
    )


def _sort_keys(
    ranks: Sequence[_RankedMember | Barrier], constraints: Sequence[Constraint], positions: Sequence[int]
) -> list[_Key]:
    """For each part, the key it is sorted by: its own, or that of the earliest member that waits for it.

    A part others wait for goes right above the earliest of them, in their group: `_generate_next_value_` goes with the
    members of its Enum, and a function a class calls at import right above the class. A barrier pulls nothing: all
    before it waits for it, early or late.
    """
    keys = [_key(ranked, position=positions[index]) for index, ranked in enumerate(ranks)]
    for constraint in sorted(constraints, key=lambda constraint: -constraint.before):
        if constraint.reason is not Reason.BARRIER and not isinstance(ranks[constraint.after], Barrier):
            keys[constraint.before] = min(keys[constraint.before], keys[constraint.after])

    return keys


def _calls_first(  # noqa: WPS210 - the groups, who reads whom, and the walk down from the readers
    ranks: Sequence[_RankedMember | Barrier],
    reads: Collection[tuple[int, int]],
) -> list[int]:
    """For each part, its place in the source, but in a group sorted by calls.

    There each member goes right below the first member of its group that reads it, and the members no other reads go
    in the order of the source; members that read each other in a ring start where the first of them is.
    """
    group_of = {
        index: ranked.rank.entry_index
        for index, ranked in enumerate(ranks)
        if isinstance(ranked, _RankedMember) and ranked.rank.sort is Sort.CALLS
    }
    # by a member, those of its group it reads
    read: dict[int, list[int]] = defaultdict(list)
    for definer, reader in sorted(reads):
        if definer in group_of and group_of[definer] == group_of.get(reader):
            read[reader].append(definer)
    unread = {each for definers in read.values() for each in definers}

    # a stack: the members no other reads on top, in the order of the source; under them those of a ring
    pending = [index for index in reversed(group_of) if index in unread]
    pending += [index for index in reversed(group_of) if index not in unread]
    placed: list[int] = []
    while pending:
        index = pending.pop()
        if index not in placed:
            placed.append(index)
            pending += reversed(read[index])

    positions = list(range(len(ranks)))
    for position, index in zip(sorted(placed), placed, strict=True):
        positions[index] = position
    return positions


def _key(ranked: _RankedMember | Barrier, *, position: int) -> _Key:
    if isinstance(ranked, Barrier):
        # when it is free, all before it went and none after it is free
        return (-1, "", position)

    name = ranked.member.name if ranked.rank.sort is Sort.NAME else ""
    return (ranked.rank.entry_index, name, position)
