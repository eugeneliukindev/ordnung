"""The order of a body decided: the parts in order, the members that move, and where each member goes and why."""

from __future__ import annotations

import bisect
import collections
import dataclasses
import enum
import functools
import graphlib
import heapq
from typing import TYPE_CHECKING

from ordnung._internal.domain.conditions import Calls, Is, PassesModuleName
from ordnung._internal.domain.groups import APP, ENUM, IS_FIELD, LOGGER, InGroup
from ordnung._internal.domain.member import Statement
from ordnung._internal.domain.order import Sort
from ordnung._internal.domain.rules import (
    Reason,
    barriers,
    enum_hooks_first,
    head_first,
    keep_order_of,
    needed_at_import,
    stays_below,
)

if TYPE_CHECKING:
    from collections.abc import Collection, Sequence

    from ordnung._internal.domain.body import Body, Owner
    from ordnung._internal.domain.conditions import Condition
    from ordnung._internal.domain.member import Member
    from ordnung._internal.domain.order import ClassOrders, Order, Rank
    from ordnung._internal.domain.rules import Constraint, Rule


type _Key = tuple[int, int, str, int]


class Scope(enum.Enum):
    """Where a member lives."""

    MODULE = enum.auto()
    CLASS = enum.auto()


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class Move:
    """A member out of order: where it is, and the member it must come right after, if any."""

    scope: Scope
    name: str
    group: str
    line: int
    column: int
    after: str | None  # the name of the member it must follow; `None` when it must come first
    after_group: str | None


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class Hold:
    """Why a member stays below a member of a group that comes after its own: that member, and the rule."""

    after: str  # the name of the member it stays after; empty for a barrier
    after_group: str  # `barrier` or `section` for a unit that stays or a comment that heads a section
    line: int  # of what it stays after; of the member below it for a section
    reason: Reason


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class Placement:
    """A member as ordnung places it: its body, its group, and what holds it, if anything."""

    owner: Owner | None  # `None` in the module
    order: str | None  # the name of the order of some classes that orders the class; `None` for `class.group-order`
    line: int
    name: str  # empty for a barrier
    group: str  # `barrier` for a unit that stays where it is
    hold: Hold | None


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class Plan:
    """The order decided for a body: the indices of its parts in order, the moves, and the placements."""

    order: tuple[int, ...]
    moves: tuple[Move, ...]
    placements: tuple[Placement, ...]  # in the order of the source


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class Planner:
    """Decides the order of a body: by the order of the module, or by that of the first order of classes that fits."""

    module_order: Order
    class_orders: ClassOrders
    registers: Condition  # a member whose decorator may register it

    def plan(self, body: Body) -> Plan:
        """The plan of a body, its classes and the members that need each other at import kept apart."""
        shared: tuple[Rule, ...] = (
            head_first,
            needed_at_import,
            barriers,
            functools.partial(keep_order_of, Reason.IMPORT_ORDER, Is(Statement.IMPORT, Statement.TYPE_CHECKING_BLOCK)),
            functools.partial(keep_order_of, Reason.REGISTRATION_ORDER, self.registers),
            # a logger is made by its name alone: the module, or the order of calls, is nothing to it; an app takes
            # the name to find its files, and may read what the calls above it made
            functools.partial(keep_order_of, Reason.CALL_ORDER, Calls() & ~InGroup(LOGGER)),
            functools.partial(stays_below, Reason.OWN_MODULE, PassesModuleName() & ~InGroup(LOGGER, APP)),
        )

        if body.owner is None:
            return _plan_of(body, self.module_order, shared, order_name=None)

        class_order = self.class_orders.order_for(body.owner.member)

        if class_order.assignments_are_fields or ENUM.holds(body.owner.member):
            assignments = {Statement.ASSIGNMENT, Statement.ANNOTATION}
            parts = [
                dataclasses.replace(part, member=dataclasses.replace(member, assignments_are_fields=True))
                if (member := part.member) is not None and member.statement in assignments
                else part
                for part in body.parts
            ]
            body = dataclasses.replace(body, parts=tuple(parts))

        rules: tuple[Rule, ...] = (
            *shared,
            functools.partial(keep_order_of, Reason.FIELD_ORDER, IS_FIELD),
            functools.partial(enum_hooks_first, IS_FIELD),
        )
        return _plan_of(body, class_order.order, rules, order_name=class_order.name)


def topological_order(  # noqa: WPS210 - the sort and the heap of what is free, side by side
    ranks: Sequence[_Ranked | None],
    constraints: Sequence[Constraint],
    reads: Collection[tuple[int, int]],
) -> list[int]:
    """The indices of the parts in order, each a member or a barrier (`None`): of those free to go, the earliest.

    A stable topological sort: of two as early, the one of the earlier group goes first, then the earlier in the
    source, or the lower name under `sort = "name"`, or the one `reads` tells is read later under `sort = "calls"`.
    """
    early = _earliest(ranks, constraints)
    positions = _calls_first(ranks, reads)
    keys = [_key(ranked, early=early[index], position=positions[index]) for index, ranked in enumerate(ranks)]

    sorter: graphlib.TopologicalSorter[int] = graphlib.TopologicalSorter(dict.fromkeys(range(len(ranks)), ()))
    for constraint in constraints:
        sorter.add(constraint.after, constraint.before)
    sorter.prepare()

    ready: list[tuple[_Key, int]] = []
    ordered: list[int] = []
    while sorter.is_active():
        for free in sorter.get_ready():
            heapq.heappush(ready, (keys[free], free))
        _, chosen = heapq.heappop(ready)
        ordered.append(chosen)
        sorter.done(chosen)

    return ordered


def longest_increasing(sequence: Sequence[int]) -> set[int]:
    """The numbers of a longest increasing subsequence."""
    tails: list[int] = []  # the position in `sequence` of the smallest tail of a run of each length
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


@dataclasses.dataclass(frozen=True, slots=True)
class _Ranked:
    """A member that may move, with the place its group gives it."""

    member: Member
    rank: Rank


def _plan_of(body: Body, order: Order, rules: Sequence[Rule], *, order_name: str | None) -> Plan:
    ranks = [None if (member := part.member) is None else _Ranked(member, order.rank(member)) for part in body.parts]
    constraints = [constraint for rule in rules for constraint in rule(body)]
    ordered = topological_order(ranks, constraints, body.reads)

    return Plan(
        order=tuple(ordered),
        moves=tuple(_moves(body, ranks, ordered, scope=Scope.MODULE if body.owner is None else Scope.CLASS)),
        placements=tuple(_placements(body, ranks, constraints, order_name=order_name)),
    )


def _moves(  # noqa: WPS231 - a move is read off the members around it
    body: Body,
    ranks: Sequence[_Ranked | None],
    ordered: Sequence[int],
    *,
    scope: Scope,
) -> list[Move]:
    """The members outside the longest run that kept its order, each against the member it now follows."""
    kept = longest_increasing(ordered)
    moves: list[Move] = []
    for position, index in enumerate(ordered):
        ranked = ranks[index]
        if index in kept or ranked is None:
            continue

        previous = ranks[ordered[position - 1]] if position else None
        moves.append(
            Move(
                scope=scope,
                name=ranked.member.name,
                group=ranked.rank.group,
                line=body.parts[index].line,
                column=body.parts[index].column,
                after=None if previous is None else previous.member.name,
                after_group=None if previous is None else previous.rank.group,
            ),
        )

    return moves


def _placements(
    body: Body,
    ranks: Sequence[_Ranked | None],
    constraints: Sequence[Constraint],
    *,
    order_name: str | None,
) -> list[Placement]:
    """Each unit of a body with its group; a member a constraint keeps below a later group, with that constraint."""
    placements: list[Placement] = []
    for index, part in enumerate(body.parts):
        ranked = ranks[index]
        if part.is_section:
            continue

        if ranked is None:
            placements.append(
                Placement(owner=body.owner, order=order_name, line=part.line, name="", group="barrier", hold=None)
            )
            continue

        holds = (_hold(body, constraint, ranked, ranks) for constraint in constraints if constraint.after == index)
        hold = next((found for found in holds if found is not None), None)
        placements.append(
            Placement(
                owner=body.owner,
                order=order_name,
                line=part.line,
                name=ranked.member.name,
                group=ranked.rank.group,
                hold=hold,
            ),
        )

    return placements


def _hold(body: Body, constraint: Constraint, ranked: _Ranked, ranks: Sequence[_Ranked | None]) -> Hold | None:
    """The hold of a constraint on a member: when what it keeps the member below is of a later group.

    A barrier holds a member when a member above it is of a later group; a section, by the line of the member below it.
    """
    before = ranks[constraint.before]
    if before is None:
        above = ranks[: constraint.before]
        if not any(other is not None and other.rank.index > ranked.rank.index for other in above):
            return None
    elif before.rank.index <= ranked.rank.index:
        return None

    held_by = body.parts[constraint.before]
    if before is not None:
        return Hold(
            after=before.member.name, after_group=before.rank.group, line=held_by.line, reason=constraint.reason
        )

    group = "section" if held_by.is_section else "barrier"
    return Hold(after="", after_group=group, line=held_by.line, reason=constraint.reason)


def _earliest(ranks: Sequence[_Ranked | None], constraints: Sequence[Constraint]) -> list[int]:
    """For each part, the earliest group of it and of the members that wait for it.

    A unit others wait for goes as early as the earliest of them would: `_generate_next_value_` goes with the members
    of its Enum. A barrier pulls nothing: all before it waits for it, early or late.
    """
    early = [len(ranks) if ranked is None else ranked.rank.index for ranked in ranks]
    for constraint in sorted(constraints, key=lambda constraint: -constraint.before):
        if constraint.reason is not Reason.BARRIER:
            early[constraint.before] = min(early[constraint.before], early[constraint.after])

    return early


def _calls_first(  # noqa: WPS210 - the groups, who reads whom, and the walk down from the readers
    ranks: Sequence[_Ranked | None],
    reads: Collection[tuple[int, int]],
) -> list[int]:
    """For each part, its place in the source, but in a group sorted by calls.

    There each member goes right below the first member of its group that reads it, and the members no other reads go
    in the order of the source; members that read each other in a ring start where the first of them is.
    """
    group_of = {
        index: ranked.rank.index
        for index, ranked in enumerate(ranks)
        if ranked is not None and ranked.rank.sort is Sort.CALLS
    }
    read: dict[int, list[int]] = collections.defaultdict(list)  # by a member, those of its group it reads
    for definer, user in sorted(reads):
        if definer in group_of and group_of[definer] == group_of.get(user):
            read[user].append(definer)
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


def _key(ranked: _Ranked | None, *, early: int, position: int) -> _Key:
    if ranked is None:
        return (-1, -1, "", position)  # a barrier: when it is free, all before it went and none after it is free

    name = ranked.member.name if ranked.rank.sort is Sort.NAME else ""
    return (early, ranked.rank.index, name, position)
