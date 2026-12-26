"""Explain a permutation using the original declarations and the constraints that held them."""

from __future__ import annotations

import bisect
from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING

from ordnung._internal.domain.body import Barrier
from ordnung._internal.domain.order import RankedMember

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ordnung._internal.domain.body import Body, BodyKind, Owner
    from ordnung._internal.domain.order import GroupedMember
    from ordnung._internal.domain.rules import Constraint, Reason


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
    # the name of the class order that orders the class; `None` for `class.order`
    order_name: str | None
    line: int
    member: GroupedMember | Barrier
    hold: Hold | None


@dataclass(frozen=True, slots=True, kw_only=True)
class Plan:
    """A decided order. Build explanations only when the caller asks for them."""

    body: Body
    ranks: tuple[RankedMember | Barrier, ...]
    constraints: tuple[Constraint, ...]
    order_name: str | None
    permutation: tuple[int, ...]

    @property
    def entry_indices(self) -> tuple[int | None, ...]:
        """The group of each original part, for spacing between new neighbours."""
        return tuple(None if isinstance(ranked, Barrier) else ranked.rank.entry_index for ranked in self.ranks)

    @property
    def moves(self) -> tuple[Move, ...]:
        """The smallest set of moves explaining the permutation."""
        return tuple(_moves(self.body, self.ranks, self.permutation))

    @property
    def placements(self) -> tuple[Placement, ...]:
        """The original positions and the constraints that overruled group order."""
        return tuple(_placements(self.body, self.ranks, self.constraints, order_name=self.order_name))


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


def _moves(body: Body, ranks: Sequence[RankedMember | Barrier], permutation: Sequence[int]) -> list[Move]:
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
                after=previous.grouped if isinstance(previous, RankedMember) else None,
            ),
        )

    return moves


def _placements(
    body: Body,
    ranks: Sequence[RankedMember | Barrier],
    constraints: Sequence[Constraint],
    *,
    order_name: str | None,
) -> list[Placement]:
    """Each member and each barrier of code with its group; a member kept below a later group, with what keeps it."""
    incoming: dict[int, list[Constraint]] = defaultdict(list)
    for constraint in constraints:
        incoming[constraint.after].append(constraint)

    placements: list[Placement] = []
    for index, (part, ranked) in enumerate(zip(body.parts, ranks, strict=True)):
        if ranked is Barrier.SECTION:
            continue

        hold = None
        if isinstance(ranked, RankedMember):
            holds = (_hold(rule, ranked, ranks, body) for rule in incoming[index])
            hold = next((found for found in holds if found is not None), None)
        member = ranked.grouped if isinstance(ranked, RankedMember) else ranked
        placements.append(Placement(owner=body.owner, order_name=order_name, line=part.line, member=member, hold=hold))

    return placements


def _hold(
    constraint: Constraint, ranked: RankedMember, ranks: Sequence[RankedMember | Barrier], body: Body
) -> Hold | None:
    """The hold of a constraint on a member: when what it keeps the member below is of a later group.

    A barrier holds a member when a member above it is of a later group; a section, by the line of the member below it.
    """
    before = ranks[constraint.before]
    if isinstance(before, Barrier):
        above = ranks[: constraint.before]
        if not any(
            isinstance(other, RankedMember) and other.rank.entry_index > ranked.rank.entry_index for other in above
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
        through=through.grouped if isinstance(through, RankedMember) else None,
    )
