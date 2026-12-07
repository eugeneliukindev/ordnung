"""The core: one file in, the same file with its members in order out."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Self

from ordnung._internal.domain.conditions import DecoratedOutside
from ordnung._internal.domain.planner import Planner
from ordnung._internal.source.file import SourceFile

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ordnung._internal.domain.order import ClassOrders, Order
    from ordnung._internal.domain.planner import Move, Placement, Plan
    from ordnung._internal.source.code_parts import SectionComments
    from ordnung._internal.source.file import TargetVersion


@dataclass(frozen=True, slots=True, kw_only=True)
class Settings:
    """How to order a file: the order of its module and the orders of its classes, and what they give way to."""

    module_order: Order
    class_orders: ClassOrders
    section_comments: SectionComments
    # globs of the decorators that register nothing
    safe_decorators: tuple[str, ...]
    target_version: TargetVersion


@dataclass(frozen=True, slots=True)
class Reordered:
    """The file in order, the members that moved to put it in order, and where each member goes."""

    source: bytes
    moves: tuple[Move, ...]
    # body by body, each in the order of the source, the module first
    placements: tuple[Placement, ...] = ()

    @classmethod
    def from_plans(cls, source: bytes, plans: Sequence[Plan]) -> Self:
        """The file in order, with the moves and the placements of the plans of its bodies."""
        placements = sorted(
            (placement for plan in plans for placement in plan.placements),
            key=lambda placement: (0 if placement.owner is None else placement.owner.line, placement.line),
        )

        return cls(source, tuple(move for plan in plans for move in plan.moves), tuple(placements))


def reorder(source: bytes, settings: Settings) -> Reordered:
    """Put the members of a module and of each of its classes in the order of the settings.

    Raises `SourceError` for a source `ast` cannot read, and `UnexpectedChangeError` when a bug of ordnung changed more
    than the order of the members.
    """
    registers = DecoratedOutside(*settings.safe_decorators)
    source_file = SourceFile.read(
        source,
        section_comments=settings.section_comments,
        target_version=settings.target_version,
        registers=registers.fits,
    )

    planner = Planner(module_order=settings.module_order, class_orders=settings.class_orders, registers=registers)
    plans = [planner.plan(body) for body in source_file.bodies]

    written = source_file.write([plan.arrangement for plan in plans], groups=[plan.groups for plan in plans])
    return Reordered.from_plans(written, plans)
