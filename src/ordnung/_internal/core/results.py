"""What ordering a file gives: the file in order, the members that moved, and where each member goes."""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING, Self

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ordnung._internal.domain.planner import Move, Placement, Plan


@dataclasses.dataclass(frozen=True, slots=True)
class Reordered:
    """The file in order, the members that moved to put it in order, and where each member goes."""

    source: bytes
    moves: tuple[Move, ...]
    placements: tuple[Placement, ...] = ()  # body by body, each in the order of the source, the module first

    @classmethod
    def from_plans(cls, source: bytes, plans: Sequence[Plan]) -> Self:
        """The file in order, with the moves and the placements of the plans of its bodies."""
        placements = sorted(
            (placement for plan in plans for placement in plan.placements),
            key=lambda placement: (0 if placement.owner is None else placement.owner.line, placement.line),
        )

        return cls(source, tuple(move for plan in plans for move in plan.moves), tuple(placements))
