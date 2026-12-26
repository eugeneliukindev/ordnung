"""Stable topological sorting with source, name or call order as the tie-breaker."""

from __future__ import annotations

import heapq
from collections import defaultdict
from graphlib import TopologicalSorter
from typing import TYPE_CHECKING

from ordnung._internal.domain.body import Barrier
from ordnung._internal.domain.order import RankedMember, Sort
from ordnung._internal.domain.rules import Reason

if TYPE_CHECKING:
    from collections.abc import Collection, Sequence

    from ordnung._internal.domain.rules import Constraint


type _Key = tuple[int, str, int]


def topological_sort(  # noqa: WPS210 - the sort and the heap of what is free, side by side
    ranks: Sequence[RankedMember | Barrier],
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


def _sort_keys(
    ranks: Sequence[RankedMember | Barrier], constraints: Sequence[Constraint], positions: Sequence[int]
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
    ranks: Sequence[RankedMember | Barrier],
    reads: Collection[tuple[int, int]],
) -> list[int]:
    """For each part, its place in the source, but in a group sorted by calls.

    There each member goes right below the first member of its group that reads it, and the members no other reads go
    in the order of the source; members that read each other in a ring start where the first of them is.
    """
    group_of = {
        index: ranked.rank.entry_index
        for index, ranked in enumerate(ranks)
        if isinstance(ranked, RankedMember) and ranked.rank.sort is Sort.CALLS
    }
    positions = list(range(len(ranks)))
    if not group_of:
        return positions

    # by a member, those of its group it reads
    read: dict[int, list[int]] = defaultdict(list)
    for definer, reader in sorted(reads):
        if definer in group_of and group_of[definer] == group_of.get(reader):
            read[reader].append(definer)
    unread = {each for definers in read.values() for each in definers}

    # a stack: the members no other reads on top, in the order of the source; under them those of a ring
    pending = [index for index in reversed(group_of) if index in unread]
    pending += [index for index in reversed(group_of) if index not in unread]
    placed: dict[int, None] = {}
    while pending:
        index = pending.pop()
        if index not in placed:
            placed[index] = None
            pending += reversed(read[index])

    for position, index in zip(sorted(placed), placed, strict=True):
        positions[index] = position
    return positions


def _key(ranked: RankedMember | Barrier, *, position: int) -> _Key:
    if isinstance(ranked, Barrier):
        # when it is free, all before it went and none after it is free
        return (-1, "", position)

    name = ranked.member.name if ranked.rank.sort is Sort.NAME else ""
    return (ranked.rank.entry_index, name, position)
